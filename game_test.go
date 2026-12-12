package main

import (
	"math"
	"os"
	"path/filepath"
	"testing"
)

func TestPlaceTowerCostAndOccupiedCell(t *testing.T) {
	g := NewGame()
	g.StartMission(0, false)
	start := g.Coins
	if !g.PlaceTower(0, 0, 0) {
		t.Fatal("first placement should succeed")
	}
	if g.Coins != start-int(CatDefs[0].Cost) {
		t.Fatal("tower cost was not deducted")
	}
	if g.PlaceTower(1, 0, 0) {
		t.Fatal("occupied cell must reject a second tower")
	}
	g.Coins = 0
	if g.PlaceTower(1, 0, 1) {
		t.Fatal("placement must fail with insufficient coins")
	}
}

func TestBattlefieldOrientation(t *testing.T) {
	if CastleX >= EnemySpawnX {
		t.Fatalf("castle must be left of the enemy gate: castle=%.1f spawn=%.1f", CastleX, EnemySpawnX)
	}
	for i := 1; i < len(TowerX); i++ {
		if TowerX[i] <= TowerX[i-1] {
			t.Fatalf("defender columns must progress left-to-right: %v", TowerX)
		}
	}
	if TowerX[0] >= EnemySpawnX || TowerX[len(TowerX)-1] >= EnemySpawnX {
		t.Fatal("all defender positions must be to the left of the enemy entry")
	}
}

func TestWaveSpawnAndEnemyAdvance(t *testing.T) {
	g := NewGame()
	g.StartMission(0, false)
	if !g.StartWave() {
		t.Fatal("wave 1 should start")
	}
	for i := 0; i < 10; i++ {
		g.Update(0.08)
	}
	if len(g.Enemies) == 0 {
		t.Fatal("first dog should spawn")
	}
	before := g.Enemies[0].X
	for i := 0; i < 20; i++ {
		g.Update(0.05)
	}
	if g.Enemies[0].X >= before {
		t.Fatal("dogs must advance from right to left")
	}
}

func TestTowerProjectileDamagesEnemy(t *testing.T) {
	g := NewGame()
	g.StartMission(0, false)
	g.Towers = []Tower{{ID: 1, Type: 0, Lane: 0, Col: 0, Level: 1, Cooldown: 0, X: 285, Y: LaneY[0]}}
	d := DogDefs["puppy"]
	g.Enemies = []Enemy{{ID: 2, Kind: "puppy", Lane: 0, X: 500, Y: LaneY[0], HP: d.HP, MaxHP: d.HP, Speed: d.Speed, Armor: d.Armor}}
	g.NextID = 3
	g.Update(0.05)
	if len(g.Projectiles) == 0 {
		t.Fatal("tower should launch a projectile")
	}
	for i := 0; i < 60; i++ {
		g.Update(0.05)
	}
	if len(g.Enemies) > 0 && g.Enemies[0].HP >= d.HP {
		t.Fatal("projectile should damage the dog")
	}
	if len(g.Projectiles) > 0 && g.Projectiles[0].Damage == 0 {
		t.Fatal("finished projectile should be cleaned up")
	}
}

func TestMissionVictoryUnlocksNextChapter(t *testing.T) {
	dir := t.TempDir()
	t.Setenv("XDG_CONFIG_HOME", dir)
	g := NewGame()
	g.StartMission(0, false)
	g.Wave = WavesPerMission
	g.CastleHP = 86
	g.finishMission()
	if g.Mode != ModeResult {
		t.Fatal("mission should enter result mode")
	}
	if g.ResultStars != 3 {
		t.Fatalf("expected 3 stars for healthy castle, got %d", g.ResultStars)
	}
	if g.Save.Unlocked != 1 {
		t.Fatalf("next chapter should unlock, got %d", g.Save.Unlocked)
	}
	b, err := os.ReadFile(filepath.Join(dir, "KoshkiKroshki", "save.json"))
	if err != nil {
		t.Fatalf("save file missing: %v", err)
	}
	if len(b) == 0 {
		t.Fatal("save file should contain progress")
	}
}

func TestLeakDamagesCastle(t *testing.T) {
	g := NewGame()
	g.StartMission(0, false)
	d := DogDefs["puppy"]
	g.Enemies = []Enemy{{ID: 1, Kind: "puppy", Lane: 0, X: CastleX + 1, Y: LaneY[0], HP: d.HP, MaxHP: d.HP, Speed: d.Speed, Leak: d.Leak}}
	g.Update(0.05)
	if g.CastleHP >= 100 {
		t.Fatal("leaking dog should damage the castle")
	}
}

func TestCompleteDemoMissionWithPreparedDefense(t *testing.T) {
	dir := t.TempDir()
	t.Setenv("XDG_CONFIG_HOME", dir)
	g := NewGame()
	g.StartMission(0, false)
	g.Coins = 5000
	// Two archer lines per lane form a reliably beatable demonstration setup.
	for lane := 0; lane < LaneCount; lane++ {
		if !g.PlaceTower(0, lane, 1) || !g.PlaceTower(0, lane, 2) {
			t.Fatalf("failed to prepare lane %d", lane)
		}
	}
	for wave := 1; wave <= WavesPerMission; wave++ {
		if !g.StartWave() {
			t.Fatalf("could not start wave %d", wave)
		}
		for tick := 0; tick < 2400 && g.WaveRunning && g.Mode == ModeGame; tick++ {
			g.Update(0.08)
		}
		if g.Mode != ModeGame && wave < WavesPerMission {
			t.Fatalf("mission ended before final wave: mode=%v wave=%d castle=%.1f", g.Mode, wave, g.CastleHP)
		}
		if g.WaveRunning {
			t.Fatalf("wave %d did not finish in the simulation", wave)
		}
	}
	if g.Mode != ModeResult || g.ResultStars == 0 {
		t.Fatalf("prepared defense should win the demo mission, mode=%v stars=%d castle=%.1f", g.Mode, g.ResultStars, g.CastleHP)
	}
}

func TestAllDemoChaptersAreCompletable(t *testing.T) {
	dir := t.TempDir()
	t.Setenv("XDG_CONFIG_HOME", dir)
	for mission := 0; mission < MissionCount; mission++ {
		g := NewGame()
		g.StartMission(mission, false)
		g.Coins = 5000
		for lane := 0; lane < LaneCount; lane++ {
			g.PlaceTower(0, lane, 1)
			g.PlaceTower(0, lane, 2)
		}
		for wave := 0; wave < WavesPerMission && g.Mode == ModeGame; wave++ {
			if !g.StartWave() {
				t.Fatalf("mission %d wave %d would not start", mission, wave+1)
			}
			for tick := 0; tick < 2400 && g.WaveRunning && g.Mode == ModeGame; tick++ {
				g.Update(0.08)
			}
		}
		if g.Mode != ModeResult || g.ResultStars == 0 {
			t.Fatalf("mission %d was not completable with prepared defense: mode=%v hp=%.1f", mission, g.Mode, g.CastleHP)
		}
	}
}

func TestAttackAnimationDoesNotRestartOnRapidFire(t *testing.T) {
	g := NewGame()
	g.StartMission(0, false)
	d := DogDefs["puppy"]
	g.Towers = []Tower{{ID: 1, Type: 0, Lane: 0, Col: 0, Level: 1, Cooldown: 0, X: 285, Y: LaneY[0]}}
	g.Enemies = []Enemy{{ID: 2, Kind: "puppy", Lane: 0, X: 500, Y: LaneY[0], HP: d.HP * 4, MaxHP: d.HP * 4, Speed: d.Speed, Armor: d.Armor}}
	g.NextID = 3
	g.Update(0.05)
	if g.Towers[0].Flash <= 0 {
		t.Fatal("first shot should start an attack animation")
	}
	g.Towers[0].Cooldown = 0 // simulate a fast repeat shot before the animation ends
	remaining := g.Towers[0].Flash
	g.Update(0.05)
	if g.Towers[0].Flash >= remaining {
		t.Fatalf("rapid fire restarted the attack animation: before %.3f, after %.3f", remaining, g.Towers[0].Flash)
	}
}

func TestAnimationFrameRates(t *testing.T) {
	if CatAnimFrames != 28 || CatIdleFrames != 16 || CatAttackFrames != 12 {
		t.Fatalf("unexpected cat animation layout: idle=%d attack=%d total=%d", CatIdleFrames, CatAttackFrames, CatAnimFrames)
	}
	if DogAnimFrames != 24 || DogAnimFPS != 24 {
		t.Fatalf("unexpected dog animation layout: frames=%d fps=%d", DogAnimFrames, DogAnimFPS)
	}
	g := NewGame()
	g.StartMission(0, false)
	d := DogDefs["puppy"]
	g.Enemies = []Enemy{{ID: 1, Kind: "puppy", Lane: 0, X: 200, Y: LaneY[0], HP: d.HP, MaxHP: d.HP, Speed: d.Speed, Armor: d.Armor}}
	g.Update(0.05)
	if got, want := g.Enemies[0].Anim, 1.2; math.Abs(got-want) > 1e-9 {
		t.Fatalf("dog animation clock = %.3f, want %.3f", got, want)
	}
}
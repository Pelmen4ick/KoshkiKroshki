package main

import (
	"encoding/json"
	"math"
	"os"
	"path/filepath"
	"time"
)

const (
	ScreenW         = 1600
	ScreenH         = 900
	LaneCount       = 5
	MissionCount    = 3
	WavesPerMission = 4
	CastleX         = 120.0
	EnemySpawnX     = 1505.0
	CatIdleFrames   = 16
	CatAttackFrames = 12
	CatAnimFrames   = CatIdleFrames + CatAttackFrames
	CatIdleFPS      = 16
	DogAnimFrames   = 24
	DogAnimFPS      = 24
)

var LaneY = [LaneCount]float64{268, 380, 492, 604, 716}
var TowerX = [5]float64{285, 445, 605, 765, 925}

type CatDef struct {
	ID, Name, ShortName, Role, Sprite             string
	Cost, Damage, Range, Rate, Splash, Slow, Heal float64
	Description                                   string
}

var CatDefs = []CatDef{
	{ID: "archer", Name: "Кот-лучник", ShortName: "Лучник", Role: "Дальний бой", Sprite: "archer", Cost: 100, Damage: 28, Range: 680, Rate: 0.88, Description: "Быстро выпускает точные стрелы по ближайшим псам."},
	{ID: "cannon", Name: "Мур-турель", ShortName: "Турель", Role: "Тяжёлый урон", Sprite: "cannon", Cost: 155, Damage: 78, Range: 610, Rate: 2.05, Splash: 55, Description: "Медленно стреляет, но наносит урон по группе врагов."},
	{ID: "mage", Name: "Кот-чародей", ShortName: "Чародей", Role: "Замедление", Sprite: "mage", Cost: 175, Damage: 25, Range: 620, Rate: 1.35, Slow: 2.8, Description: "Поражает магией и замедляет собак."},
	{ID: "guard", Name: "Кот-страж", ShortName: "Страж", Role: "Ближняя оборона", Sprite: "guard", Cost: 130, Damage: 42, Range: 235, Rate: 1.1, Description: "Надёжно держит линию и бьёт врагов рядом."},
	{ID: "bomber", Name: "Бомбокот", ShortName: "Бомбокот", Role: "Взрывной урон", Sprite: "bomber", Cost: 210, Damage: 112, Range: 580, Rate: 2.8, Splash: 105, Description: "Бросает бомбы, задевающие сразу несколько собак."},
	{ID: "medic", Name: "Кото-медик", ShortName: "Медик", Role: "Поддержка", Sprite: "medic", Cost: 165, Damage: 0, Range: 420, Rate: 3.0, Heal: 16, Description: "Периодически лечит крепость и ближайших союзников."},
}

type DogDef struct {
	ID, Name, Sprite               string
	HP, Speed, Reward, Leak, Armor float64
	Scale                          float64
}

var DogDefs = map[string]DogDef{
	"puppy":    {ID: "puppy", Name: "Двортерьер", Sprite: "puppy", HP: 88, Speed: 39, Reward: 14, Leak: 5, Scale: 0.83},
	"runner":   {ID: "runner", Name: "Шустрик", Sprite: "runner", HP: 62, Speed: 66, Reward: 16, Leak: 6, Scale: 0.78},
	"bulldog":  {ID: "bulldog", Name: "Бульдог", Sprite: "bulldog", HP: 245, Speed: 23, Reward: 25, Leak: 12, Armor: 0.2, Scale: 1.05},
	"doberman": {ID: "doberman", Name: "Доберман", Sprite: "doberman", HP: 135, Speed: 49, Reward: 20, Leak: 8, Scale: 0.9},
	"boss":     {ID: "boss", Name: "Грозный Босс", Sprite: "boss", HP: 1180, Speed: 17, Reward: 130, Leak: 35, Armor: 0.28, Scale: 1.5},
}

type Tower struct {
	ID       int     `json:"id"`
	Type     int     `json:"type"`
	Lane     int     `json:"lane"`
	Col      int     `json:"col"`
	Level    int     `json:"level"`
	Cooldown float64 `json:"cooldown"`
	Flash    float64 `json:"flash"`
	X, Y     float64
}

type Enemy struct {
	ID                         int    `json:"id"`
	Kind                       string `json:"kind"`
	Lane                       int    `json:"lane"`
	X, Y                       float64
	HP, MaxHP                  float64
	Speed, Reward, Leak, Armor float64
	SlowTimer                  float64
	HitFlash                   float64
	Anim                       float64
}

type Projectile struct {
	X, Y, Speed    float64
	TargetID       int
	Damage, Splash float64
	Kind           string
	Slow           float64
}

type Particle struct {
	X, Y, VX, VY  float64
	Life, MaxLife float64
	Kind          string
}

type SaveData struct {
	Unlocked int               `json:"unlocked"`
	Stars    [MissionCount]int `json:"stars"`
	BestHP   [MissionCount]int `json:"best_hp"`
	Wins     int               `json:"wins"`
	Sound    bool              `json:"sound"`
	Music    bool              `json:"music"`
}

type Mode int

const (
	ModeMenu Mode = iota
	ModeCampaign
	ModeGame
	ModeResult
	ModeSettings
	ModeCodex
)

type Game struct {
	Mode            Mode
	Mission         int
	Coins           int
	CastleHP        float64
	MaxCastleHP     float64
	Wave            int
	WaveRunning     bool
	WaveRemaining   int
	WaveTimer       float64
	Spawned         int
	SpawnTotal      int
	Towers          []Tower
	Enemies         []Enemy
	Projectiles     []Projectile
	Particles       []Particle
	NextID          int
	SelectedType    int
	SelectedTower   int
	Dragging        bool
	DragX, DragY    float64
	MouseX, MouseY  float64
	Speed           float64
	Paused          bool
	GameTime        float64
	IncomeTimer     float64
	WaveClearTimer  float64
	TutorialStep    int
	Tutorial        bool
	AbilityCooldown float64
	Toast           string
	ToastTimer      float64
	ResultStars     int
	Reward          int
	Save            SaveData
	SettingsReturn  Mode
	LastTick        time.Time
	MenuPaw         float64
	SoundEnabled    bool
	MusicEnabled    bool
	Fullscreen      bool
}

func NewGame() *Game {
	g := &Game{Mode: ModeMenu, SelectedType: -1, SelectedTower: -1, Speed: 1, SoundEnabled: true, MusicEnabled: false}
	g.LoadSave()
	g.SoundEnabled = g.Save.Sound
	// Keep music off on startup; users can explicitly enable it after the game window is ready.
	g.MusicEnabled = false
	g.Save.Music = false
	g.LastTick = time.Now()
	return g
}

func (g *Game) StartMission(m int, tutorial bool) {
	if m < 0 {
		m = 0
	}
	if m >= MissionCount {
		m = MissionCount - 1
	}
	g.Mission = m
	g.Mode = ModeGame
	g.Coins = 430 + m*35
	g.CastleHP = 100
	g.MaxCastleHP = 100
	g.Wave = 0
	g.WaveRunning = false
	g.WaveRemaining = 0
	g.WaveTimer = 0
	g.Spawned = 0
	g.SpawnTotal = 0
	g.Towers = nil
	g.Enemies = nil
	g.Projectiles = nil
	g.Particles = nil
	g.NextID = 1
	g.SelectedType = -1
	g.SelectedTower = -1
	g.Speed = 1
	g.Paused = false
	g.GameTime = 0
	g.IncomeTimer = 0
	g.WaveClearTimer = 0
	g.Tutorial = tutorial && m == 0
	g.TutorialStep = 0
	g.AbilityCooldown = 0
	g.Toast = ""
	g.ToastTimer = 0
	g.LastTick = time.Now()
}

func (g *Game) StartWave() bool {
	if g.Mode != ModeGame || g.WaveRunning || g.Wave >= WavesPerMission {
		return false
	}
	g.Wave++
	g.WaveRunning = true
	g.WaveTimer = 0.7
	g.Spawned = 0
	g.SpawnTotal = 6 + g.Wave*2 + g.Mission*2
	if g.Wave == WavesPerMission {
		g.SpawnTotal++
	}
	g.WaveRemaining = g.SpawnTotal
	g.WaveClearTimer = 0
	g.toast("Волна началась! Держите оборону.", 2.4)
	return true
}

func (g *Game) spawnEnemy() {
	kind := "puppy"
	switch {
	case g.Wave == 1:
		kind = "puppy"
	case g.Wave == 2:
		if g.Spawned%3 == 1 {
			kind = "runner"
		} else {
			kind = "puppy"
		}
	case g.Wave == 3:
		if g.Spawned%3 == 0 {
			kind = "bulldog"
		} else if g.Spawned%3 == 1 {
			kind = "doberman"
		} else {
			kind = "puppy"
		}
	case g.Wave == 4:
		if g.Spawned%4 == 0 {
			kind = "bulldog"
		} else if g.Spawned%2 == 0 {
			kind = "runner"
		} else {
			kind = "doberman"
		}
	}
	if g.Wave == WavesPerMission && g.Spawned == g.SpawnTotal-1 {
		kind = "boss"
	}
	if g.Mission == 1 && g.Wave >= 2 && g.Spawned%3 == 0 && kind == "puppy" {
		kind = "runner"
	}
	if g.Mission == 2 && g.Wave >= 2 && g.Spawned%4 == 0 && kind != "boss" {
		kind = "bulldog"
	}
	lane := (g.Spawned*3 + g.Wave + g.Mission) % LaneCount
	if kind == "boss" {
		lane = (g.Mission + 2) % LaneCount
	}
	d := DogDefs[kind]
	e := Enemy{ID: g.NextID, Kind: kind, Lane: lane, X: EnemySpawnX, Y: LaneY[lane], HP: d.HP * (1 + float64(g.Mission)*0.12), MaxHP: d.HP * (1 + float64(g.Mission)*0.12), Speed: d.Speed * (1 + float64(g.Mission)*0.04), Reward: d.Reward, Leak: d.Leak, Armor: d.Armor, Anim: float64(g.Spawned) * 0.7}
	g.NextID++
	g.Enemies = append(g.Enemies, e)
	g.WaveRemaining--
	g.Spawned++
	g.spawnParticles(e.X+10, e.Y+12, "dust", 4)
}

func (g *Game) Update(dt float64) {
	if dt < 0 {
		dt = 0
	}
	if dt > 0.08 {
		dt = 0.08
	}
	g.MenuPaw += dt
	if g.ToastTimer > 0 {
		g.ToastTimer -= dt
		if g.ToastTimer <= 0 {
			g.Toast = ""
		}
	}
	if g.Mode != ModeGame || g.Paused {
		return
	}
	dt *= g.Speed
	g.GameTime += dt
	g.IncomeTimer += dt
	g.AbilityCooldown = math.Max(0, g.AbilityCooldown-dt)
	if g.IncomeTimer >= 9 {
		g.Coins += 20
		g.IncomeTimer -= 9
	}
	if g.WaveRunning {
		g.WaveTimer -= dt
		if g.WaveRemaining > 0 && g.WaveTimer <= 0 {
			g.spawnEnemy()
			g.WaveTimer = 1.30 + float64(g.Mission)*0.08
		}
	}
	// Enemies advance from the RIGHT towards the cat fortress on the LEFT.
	for i := range g.Enemies {
		e := &g.Enemies[i]
		if e.HP <= 0 {
			continue
		}
		e.Anim += dt * float64(DogAnimFPS)
		e.HitFlash = math.Max(0, e.HitFlash-dt)
		e.SlowTimer = math.Max(0, e.SlowTimer-dt)
		slow := 1.0
		if e.SlowTimer > 0 {
			slow = 0.47
		}
		e.X -= e.Speed * slow * dt
		if e.X <= CastleX {
			g.CastleHP -= e.Leak
			e.HP = 0
			g.spawnParticles(CastleX-30, e.Y, "impact", 18)
			g.toast("Пёс прорвался к крепости!", 1.7)
		}
	}
	// Towers select the nearest living enemy to their RIGHT and fire toward the gate.
	for i := range g.Towers {
		t := &g.Towers[i]
		if t.Flash > 0 {
			t.Flash = math.Max(0, t.Flash-dt)
		}
		t.Cooldown -= dt
		def := CatDefs[t.Type]
		if t.Type == 5 {
			if t.Cooldown <= 0 {
				g.CastleHP = math.Min(g.MaxCastleHP, g.CastleHP+def.Heal)
				for j := range g.Towers {
					if i != j && g.Towers[j].Lane == t.Lane && math.Abs(g.Towers[j].X-t.X) < 280 {
						g.Towers[j].Flash = 0.40
					}
				}
				t.Cooldown = def.Rate * (1 - float64(t.Level-1)*0.12)
				g.spawnParticles(t.X, t.Y-30, "heal", 5)
			}
			continue
		}
		if t.Cooldown > 0 {
			continue
		}
		best := -1
		bestDist := def.Range + 1
		for j := range g.Enemies {
			e := &g.Enemies[j]
			if e.HP <= 0 || e.Lane != t.Lane || e.X <= t.X {
				continue
			}
			d := e.X - t.X
			if d <= def.Range && d < bestDist {
				best = j
				bestDist = d
			}
		}
		if best >= 0 {
			e := g.Enemies[best]
			damage := def.Damage * (1 + 0.38*float64(t.Level-1))
			p := Projectile{X: t.X + 25, Y: t.Y - 30, Speed: 470, TargetID: e.ID, Damage: damage, Splash: def.Splash, Kind: def.ID, Slow: def.Slow}
			if t.Type == 2 {
				p.Speed = 360
			}
			if t.Type == 1 || t.Type == 4 {
				p.Speed = 320
			}
			g.Projectiles = append(g.Projectiles, p)
			t.Cooldown = def.Rate * (1 - float64(t.Level-1)*0.12)
			// Do not restart an attack animation when a faster game speed causes
			// the next shot before the current 12-frame sequence has finished.
			if t.Flash <= 0 {
				t.Flash = 0.48
			}
			g.spawnParticles(t.X+17, t.Y-38, "muzzle", 3)
		}
	}
	// Projectiles track target position; impact applies armor, splash and status effects.
	for i := range g.Projectiles {
		p := &g.Projectiles[i]
		p.X += p.Speed * dt
		target := -1
		for j := range g.Enemies {
			if g.Enemies[j].ID == p.TargetID && g.Enemies[j].HP > 0 {
				target = j
				break
			}
		}
		if target < 0 {
			p.Damage = 0
			continue
		}
		e := &g.Enemies[target]
		if p.X >= e.X-8 {
			g.hitEnemy(target, p)
			p.Damage = 0
		}
	}
	// Remove completed or orphaned projectiles so long sessions do not accumulate dead shots.
	projectiles := g.Projectiles[:0]
	for _, p := range g.Projectiles {
		if p.Damage > 0 {
			projectiles = append(projectiles, p)
		}
	}
	g.Projectiles = projectiles
	// Award coins and remove defeated enemies.
	alive := g.Enemies[:0]
	for i := range g.Enemies {
		e := g.Enemies[i]
		if e.HP <= 0 {
			if e.X > CastleX+5 && e.X < EnemySpawnX {
				g.Coins += int(e.Reward)
				g.spawnParticles(e.X, e.Y-20, "coin", 7)
			}
		} else {
			alive = append(alive, e)
		}
	}
	g.Enemies = alive
	// Particle simulation.
	for i := range g.Particles {
		p := &g.Particles[i]
		p.X += p.VX * dt
		p.Y += p.VY * dt
		p.Life -= dt
		if p.Kind == "dust" || p.Kind == "impact" {
			p.VY += 45 * dt
		}
	}
	parts := g.Particles[:0]
	for _, p := range g.Particles {
		if p.Life > 0 {
			parts = append(parts, p)
		}
	}
	g.Particles = parts
	if g.CastleHP <= 0 {
		g.CastleHP = 0
		g.WaveRunning = false
		g.Mode = ModeResult
		g.ResultStars = 0
		g.Reward = 0
		g.toast("Крепость пала. Попробуйте другую расстановку.", 5)
		return
	}
	if g.WaveRunning && g.WaveRemaining == 0 && len(g.Enemies) == 0 {
		g.WaveRunning = false
		g.WaveClearTimer = 0
		g.Coins += 42 + g.Mission*8
		g.toast("Волна отражена! +монеты за оборону", 3)
		if g.Wave >= WavesPerMission {
			g.finishMission()
		}
	}
}

func (g *Game) hitEnemy(index int, p *Projectile) {
	if index < 0 || index >= len(g.Enemies) {
		return
	}
	e := &g.Enemies[index]
	dmg := p.Damage * (1 - e.Armor)
	e.HP -= dmg
	e.HitFlash = 0.16
	if p.Slow > 0 {
		e.SlowTimer = math.Max(e.SlowTimer, p.Slow)
	}
	kind := "hit"
	if p.Kind == "mage" {
		kind = "magic"
	}
	if p.Kind == "cannon" || p.Kind == "bomber" {
		kind = "explosion"
	}
	g.spawnParticles(e.X, e.Y-20, kind, 6)
	if p.Splash > 0 {
		for j := range g.Enemies {
			o := &g.Enemies[j]
			if o.ID != e.ID && o.HP > 0 && o.Lane == e.Lane && math.Abs(o.X-e.X) <= p.Splash {
				o.HP -= dmg * 0.72
				o.HitFlash = 0.14
			}
		}
	}
}

func (g *Game) finishMission() {
	g.Mode = ModeResult
	percent := g.CastleHP / g.MaxCastleHP
	stars := 1
	if percent >= 0.45 {
		stars = 2
	}
	if percent >= 0.78 {
		stars = 3
	}
	g.ResultStars = stars
	g.Reward = 180 + g.Mission*55 + stars*35
	g.Coins += g.Reward
	if stars > g.Save.Stars[g.Mission] {
		g.Save.Stars[g.Mission] = stars
	}
	if int(g.CastleHP) > g.Save.BestHP[g.Mission] {
		g.Save.BestHP[g.Mission] = int(g.CastleHP)
	}
	if g.Save.Unlocked < g.Mission+1 && g.Mission+1 < MissionCount {
		g.Save.Unlocked = g.Mission + 1
	}
	g.Save.Wins++
	g.Save.Sound = g.SoundEnabled
	g.Save.Music = g.MusicEnabled
	g.SaveSave()
}

func (g *Game) spawnParticles(x, y float64, kind string, count int) {
	for i := 0; i < count; i++ {
		a := float64((i*47+len(g.Particles)*13)%360) * math.Pi / 180
		sp := 25 + float64((i*17)%65)
		life := 0.30 + float64(i%4)*0.11
		g.Particles = append(g.Particles, Particle{X: x, Y: y, VX: math.Cos(a) * sp, VY: math.Sin(a)*sp - 18, Life: life, MaxLife: life, Kind: kind})
	}
}
func (g *Game) toast(s string, d float64) { g.Toast = s; g.ToastTimer = d }

func (g *Game) PlaceTower(kind, lane, col int) bool {
	if kind < 0 || kind >= len(CatDefs) || lane < 0 || lane >= LaneCount || col < 0 || col >= len(TowerX) {
		return false
	}
	cost := int(CatDefs[kind].Cost)
	if g.Coins < cost {
		g.toast("Не хватает монет!", 1.8)
		return false
	}
	for _, t := range g.Towers {
		if t.Lane == lane && t.Col == col {
			g.toast("Эта клетка уже занята.", 1.6)
			return false
		}
	}
	g.Coins -= cost
	t := Tower{ID: g.NextID, Type: kind, Lane: lane, Col: col, Level: 1, X: TowerX[col], Y: LaneY[lane], Cooldown: 0.25}
	g.NextID++
	g.Towers = append(g.Towers, t)
	g.SelectedTower = t.ID
	g.SelectedType = -1
	g.spawnParticles(t.X, t.Y, "place", 12)
	if g.Tutorial && g.TutorialStep == 0 {
		g.TutorialStep = 1
		g.toast("Отлично! Теперь можно начать первую волну.", 3.2)
	}
	return true
}

func (g *Game) UpgradeSelected() bool {
	idx := g.towerIndex(g.SelectedTower)
	if idx < 0 {
		return false
	}
	t := &g.Towers[idx]
	if t.Level >= 3 {
		g.toast("У бойца максимальный уровень.", 1.8)
		return false
	}
	cost := 75 + t.Level*70
	if g.Coins < cost {
		g.toast("Не хватает монет для улучшения.", 1.8)
		return false
	}
	g.Coins -= cost
	t.Level++
	g.toast("Боец стал сильнее!", 1.8)
	g.spawnParticles(t.X, t.Y-35, "level", 10)
	return true
}
func (g *Game) SellSelected() bool {
	idx := g.towerIndex(g.SelectedTower)
	if idx < 0 {
		return false
	}
	t := g.Towers[idx]
	value := int(CatDefs[t.Type].Cost*0.58) + (t.Level-1)*42
	g.Coins += value
	g.Towers = append(g.Towers[:idx], g.Towers[idx+1:]...)
	g.SelectedTower = -1
	g.toast("Боец возвращён в отряд.", 1.8)
	return true
}
func (g *Game) towerIndex(id int) int {
	for i := range g.Towers {
		if g.Towers[i].ID == id {
			return i
		}
	}
	return -1
}
func (g *Game) UseFreeze() bool {
	if g.Mode != ModeGame || g.AbilityCooldown > 0 || g.Coins < 90 {
		return false
	}
	g.Coins -= 90
	g.AbilityCooldown = 18
	for i := range g.Enemies {
		g.Enemies[i].SlowTimer = math.Max(g.Enemies[i].SlowTimer, 3.8)
		g.Enemies[i].HP -= 28
	}
	g.spawnParticles(800, 475, "magic", 50)
	g.toast("Ледяная волна! Все собаки замедлены.", 2.5)
	return true
}

func (g *Game) SavePath() string {
	dir, err := os.UserConfigDir()
	if err != nil {
		dir = os.TempDir()
	}
	dir = filepath.Join(dir, "KoshkiKroshki")
	_ = os.MkdirAll(dir, 0755)
	return filepath.Join(dir, "save.json")
}
func (g *Game) LoadSave() {
	g.Save = SaveData{Unlocked: 0, Sound: true, Music: false}
	b, err := os.ReadFile(g.SavePath())
	if err == nil {
		var s SaveData
		if json.Unmarshal(b, &s) == nil {
			if s.Unlocked < 0 {
				s.Unlocked = 0
			}
			if s.Unlocked >= MissionCount {
				s.Unlocked = MissionCount - 1
			}
			g.Save = s
		}
	}
}
func (g *Game) SaveSave() {
	b, err := json.MarshalIndent(g.Save, "", "  ")
	if err == nil {
		_ = os.WriteFile(g.SavePath(), b, 0644)
	}
}
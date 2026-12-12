package main

import (
	"bytes"
	"crypto/sha256"
	"fmt"
	"image/png"
	"io/fs"
	"testing"
)

// The Windows renderer loads only exact-size PNG files embedded in the EXE.
// This manifest catches the kind of silent filename/size mismatch that used
// to make some menu characters disappear in the packaged application.
func TestEmbeddedRuntimeAssetManifest(t *testing.T) {
	expected := map[string][2]int{}
	for _, name := range []string{"menu_background.png", "map_greendale.png", "map_moonvale.png", "map_frosthollow.png"} {
		expected[name] = [2]int{1600, 900}
	}
	cats := []string{"archer", "cannon", "mage", "guard", "bomber", "medic"}
	for _, cat := range cats {
		for frame := 0; frame < CatAnimFrames; frame++ {
			for _, size := range []int{148, 154} {
				name := fmt.Sprintf("cat_%s_%d_%dx%d.png", cat, frame, size, size)
				expected[name] = [2]int{size, size}
			}
		}
		expected[fmt.Sprintf("cat_%s_0_78x75.png", cat)] = [2]int{78, 75}
		expected[fmt.Sprintf("cat_%s_0_96x96.png", cat)] = [2]int{96, 96}
		expected[fmt.Sprintf("cat_%s_0_145x145.png", cat)] = [2]int{145, 145}
	}
	expected["cat_mage_0_70x70.png"] = [2]int{70, 70}
	for frame := 0; frame < 4; frame++ {
		expected[fmt.Sprintf("cat_archer_%d_350x350.png", frame)] = [2]int{350, 350}
		expected[fmt.Sprintf("cat_mage_%d_260x260.png", frame)] = [2]int{260, 260}
	}
	dogs := map[string]int{"puppy": 152, "runner": 143, "bulldog": 193, "doberman": 165, "boss": 238}
	for dog, size := range dogs {
		for frame := 0; frame < DogAnimFrames; frame++ {
			name := fmt.Sprintf("dog_%s_%d_%dx%d.png", dog, frame, size, size)
			expected[name] = [2]int{size, size}
		}
	}

	files, err := fs.Glob(assetFS, "assets/*.png")
	if err != nil {
		t.Fatal(err)
	}
	if len(files) != len(expected) {
		t.Fatalf("embedded PNG count = %d, want %d", len(files), len(expected))
	}
	for name, want := range expected {
		data, err := assetFS.ReadFile("assets/" + name)
		if err != nil {
			t.Errorf("missing runtime asset %s: %v", name, err)
			continue
		}
		cfg, err := png.DecodeConfig(bytes.NewReader(data))
		if err != nil {
			t.Errorf("invalid PNG %s: %v", name, err)
			continue
		}
		if cfg.Width != want[0] || cfg.Height != want[1] {
			t.Errorf("asset %s is %dx%d; want %dx%d", name, cfg.Width, cfg.Height, want[0], want[1])
		}
	}
	for _, name := range []string{"music.wav", "click.wav", "game_icon.ico"} {
		if _, err := assetFS.ReadFile("assets/" + name); err != nil {
			t.Errorf("missing embedded non-PNG resource %s: %v", name, err)
		}
	}
}

func TestAnimatedFramesAreNotDuplicates(t *testing.T) {
	sets := []struct {
		name  string
		files []string
	}{}
	for _, cat := range []string{"archer", "cannon", "mage", "guard", "bomber", "medic"} {
		set := struct {
			name  string
			files []string
		}{name: "cat " + cat}
		for frame := 0; frame < CatAnimFrames; frame++ {
			set.files = append(set.files, fmt.Sprintf("cat_%s_%d_148x148.png", cat, frame))
		}
		sets = append(sets, set)
	}
	for _, dog := range []struct {
		name string
		size int
	}{{"puppy", 152}, {"runner", 143}, {"bulldog", 193}, {"doberman", 165}, {"boss", 238}} {
		set := struct {
			name  string
			files []string
		}{name: "dog " + dog.name}
		for frame := 0; frame < DogAnimFrames; frame++ {
			set.files = append(set.files, fmt.Sprintf("dog_%s_%d_%dx%d.png", dog.name, frame, dog.size, dog.size))
		}
		sets = append(sets, set)
	}
	for _, set := range sets {
		seen := map[[32]byte]string{}
		for _, name := range set.files {
			b, err := assetFS.ReadFile("assets/" + name)
			if err != nil {
				t.Fatalf("%s: %v", name, err)
			}
			h := sha256.Sum256(b)
			if previous, ok := seen[h]; ok {
				t.Errorf("%s has duplicate animation frames: %s and %s", set.name, previous, name)
			}
			seen[h] = name
		}
	}
}

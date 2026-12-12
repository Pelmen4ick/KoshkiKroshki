//go:build windows

package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"image"
	"image/draw"
	_ "image/png"
	"math"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

var (
	user32   = syscall.NewLazyDLL("user32.dll")
	gdi32    = syscall.NewLazyDLL("gdi32.dll")
	kernel32 = syscall.NewLazyDLL("kernel32.dll")
	msimg32  = syscall.NewLazyDLL("msimg32.dll")
	winmm    = syscall.NewLazyDLL("winmm.dll")

	pRegisterClassEx    = user32.NewProc("RegisterClassExW")
	pCreateWindowEx     = user32.NewProc("CreateWindowExW")
	pDefWindowProc      = user32.NewProc("DefWindowProcW")
	pShowWindow         = user32.NewProc("ShowWindow")
	pUpdateWindow       = user32.NewProc("UpdateWindow")
	pGetMessage         = user32.NewProc("GetMessageW")
	pTranslateMessage   = user32.NewProc("TranslateMessage")
	pDispatchMessage    = user32.NewProc("DispatchMessageW")
	pPostQuitMessage    = user32.NewProc("PostQuitMessage")
	pDestroyWindow      = user32.NewProc("DestroyWindow")
	pBeginPaint         = user32.NewProc("BeginPaint")
	pEndPaint           = user32.NewProc("EndPaint")
	pInvalidateRect     = user32.NewProc("InvalidateRect")
	pSetTimer           = user32.NewProc("SetTimer")
	pKillTimer          = user32.NewProc("KillTimer")
	pGetClientRect      = user32.NewProc("GetClientRect")
	pSetWindowText      = user32.NewProc("SetWindowTextW")
	pGetModuleHandle    = kernel32.NewProc("GetModuleHandleW")
	pGetLastError       = kernel32.NewProc("GetLastError")
	pSetProcessDPIAware = user32.NewProc("SetProcessDPIAware")
	pGetSystemMetrics   = user32.NewProc("GetSystemMetrics")
	pSetWindowLong      = user32.NewProc("SetWindowLongPtrW")
	pSetWindowPos       = user32.NewProc("SetWindowPos")
	pGetWindowRect      = user32.NewProc("GetWindowRect")
	pAdjustWindowRectEx = user32.NewProc("AdjustWindowRectEx")
	pSetBrushOrgEx      = gdi32.NewProc("SetBrushOrgEx")
	pSetStretchBltMode  = gdi32.NewProc("SetStretchBltMode")
	pMessageBox         = user32.NewProc("MessageBoxW")
	pPostMessage        = user32.NewProc("PostMessageW")
	pSendMessage        = user32.NewProc("SendMessageW")
	pLoadImage          = user32.NewProc("LoadImageW")
	pDestroyIcon        = user32.NewProc("DestroyIcon")
	pSetCapture         = user32.NewProc("SetCapture")
	pReleaseCapture     = user32.NewProc("ReleaseCapture")

	pCreateCompatibleDC     = gdi32.NewProc("CreateCompatibleDC")
	pCreateCompatibleBitmap = gdi32.NewProc("CreateCompatibleBitmap")
	pSelectObject           = gdi32.NewProc("SelectObject")
	pDeleteObject           = gdi32.NewProc("DeleteObject")
	pDeleteDC               = gdi32.NewProc("DeleteDC")
	pBitBlt                 = gdi32.NewProc("BitBlt")
	pStretchBlt             = gdi32.NewProc("StretchBlt")
	pCreateDIBSection       = gdi32.NewProc("CreateDIBSection")
	pCreateSolidBrush       = gdi32.NewProc("CreateSolidBrush")
	pCreatePen              = gdi32.NewProc("CreatePen")
	pFillRect               = user32.NewProc("FillRect")
	pRoundRect              = gdi32.NewProc("RoundRect")
	pRectangle              = gdi32.NewProc("Rectangle")
	pEllipse                = gdi32.NewProc("Ellipse")
	pMoveToEx               = gdi32.NewProc("MoveToEx")
	pLineTo                 = gdi32.NewProc("LineTo")
	pPolygon                = gdi32.NewProc("Polygon")
	pSetTextColor           = gdi32.NewProc("SetTextColor")
	pSetBkMode              = gdi32.NewProc("SetBkMode")
	pCreateFont             = gdi32.NewProc("CreateFontW")
	pDrawText               = user32.NewProc("DrawTextW")
	pAlphaBlend             = msimg32.NewProc("AlphaBlend")
	pPlaySound              = winmm.NewProc("PlaySoundW")
)

const (
	WM_DESTROY          = 0x0002
	WM_SIZE             = 0x0005
	WM_PAINT            = 0x000F
	WM_ERASEBKGND       = 0x0014
	WM_SETICON          = 0x0080
	WM_CLOSE            = 0x0010
	WM_KEYDOWN          = 0x0100
	WM_LBUTTONDOWN      = 0x0201
	WM_LBUTTONUP        = 0x0202
	WM_MOUSEMOVE        = 0x0200
	WM_TIMER            = 0x0113
	WS_OVERLAPPEDWINDOW = 0x00CF0000
	WS_VISIBLE          = 0x10000000
	CW_USEDEFAULT       = 0x80000000
	SW_SHOW             = 5
	GWLP_USERDATA       = -21
	SRCCOPY             = 0x00CC0020
	DIB_RGB_COLORS      = 0
	BI_RGB              = 0
	TRANSPARENT         = 1
	FW_NORMAL           = 400
	FW_BOLD             = 700
	DT_LEFT             = 0x0000
	DT_CENTER           = 0x0001
	DT_VCENTER          = 0x0004
	DT_WORDBREAK        = 0x0010
	DT_SINGLELINE       = 0x0020
	DT_NOPREFIX         = 0x0800
	AC_SRC_OVER         = 0
	AC_SRC_ALPHA        = 1
	SND_ASYNC           = 0x0001
	SND_NODEFAULT       = 0x0002
	SND_MEMORY          = 0x0004
	SND_LOOP            = 0x0008
	VK_ESCAPE           = 0x1B
	VK_SPACE            = 0x20
	VK_F11              = 0x7A
)

type POINT struct{ X, Y int32 }
type RECT struct{ Left, Top, Right, Bottom int32 }
type MSG struct {
	HWnd     uintptr
	Message  uint32
	WParam   uintptr
	LParam   uintptr
	Time     uint32
	Pt       POINT
	LPrivate uint32 // Windows x64 MSG is 48 bytes; GetMessageW writes this field too.
}
type PAINTSTRUCT struct {
	HDC         uintptr
	Erase       int32
	RcPaint     RECT
	Restore     int32
	IncUpdate   int32
	RGBReserved [32]byte
}
type WNDCLASSEX struct {
	CbSize        uint32
	Style         uint32
	LpfnWndProc   uintptr
	CbClsExtra    int32
	CbWndExtra    int32
	HInstance     uintptr
	HIcon         uintptr
	HCursor       uintptr
	HbrBackground uintptr
	LpszMenuName  *uint16
	LpszClassName *uint16
	HIconSm       uintptr
}
type BITMAPINFOHEADER struct {
	Size          uint32
	Width         int32
	Height        int32
	Planes        uint16
	BitCount      uint16
	Compression   uint32
	SizeImage     uint32
	XPelsPerMeter int32
	YPelsPerMeter int32
	ClrUsed       uint32
	ClrImportant  uint32
}
type BITMAPINFO struct {
	Header BITMAPINFOHEADER
	Colors [1]uint32
}

type Bitmap struct {
	DC     uintptr
	Handle uintptr
	W, H   int
	Name   string
}

type App struct {
	Game                   *Game
	Wnd                    uintptr
	ClientW, ClientH       int
	Fonts                  map[string]uintptr
	Images                 map[string]*Bitmap
	Icon                   uintptr
	BackDC                 uintptr
	BackBmp                uintptr
	OldBack                uintptr
	PresentDC              uintptr
	PresentBmp             uintptr
	PresentOld             uintptr
	PresentW, PresentH     int
	LastFrame              time.Time
	CursorX, CursorY       float64
	DragStartX, DragStartY float64
	Moved                  bool
	Running                bool
	MusicData              []byte
	SoundData              []byte
	Fullscreen             bool
	WindowStyle            uintptr
	WindowRect             RECT
	FatalShown             bool
	Loading                bool
	LoadDone, LoadTotal    int
	LoadLabel              string
}

var app *App
var wndProcCallback = syscall.NewCallback(safeWndProc)

func main() {
	// Win32 window creation, timers and GetMessage must stay on the same
	// operating-system thread. Without this lock Go may resume the message
	// loop on another thread, leaving the window queue unserviced.
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	defer func() {
		if r := recover(); r != nil {
			writeStartupLog("PANIC in main: %v", r)
			showStartupError(fmt.Sprintf("Игра столкнулась с внутренней ошибкой.\nПодробности записаны в startup.log.\n\n%v", r))
		}
	}()
	resetStartupLog()
	writeStartupLog("Запуск приложения; Go=%s; GOOS=windows; GOARCH=amd64; sizeof(MSG)=%d; sizeof(WNDCLASSEX)=%d; sizeof(PAINTSTRUCT)=%d; sizeof(BITMAPINFOHEADER)=%d",
		runtime.Version(), unsafe.Sizeof(MSG{}), unsafe.Sizeof(WNDCLASSEX{}), unsafe.Sizeof(PAINTSTRUCT{}), unsafe.Sizeof(BITMAPINFOHEADER{}))
	// These are the exact Windows x64 ABI sizes. A mismatch means an API call
	// could overwrite Go memory (the previous build had a short MSG struct).
	if unsafe.Sizeof(MSG{}) != 48 || unsafe.Sizeof(WNDCLASSEX{}) != 80 || unsafe.Sizeof(PAINTSTRUCT{}) != 72 || unsafe.Sizeof(BITMAPINFOHEADER{}) != 40 {
		writeStartupLog("Неверная разметка Win32 ABI; запуск остановлен до создания окна")
		showStartupError("Ошибка совместимости с Windows x64. Диагностика записана в startup.log.")
		return
	}
	pSetProcessDPIAware.Call()
	app = &App{Game: NewGame(), Fonts: map[string]uintptr{}, Images: map[string]*Bitmap{}, Running: true, LastFrame: time.Now()}
	instance, _, _ := pGetModuleHandle.Call(0)
	className, _ := syscall.UTF16PtrFromString("KoshkiKroshkiNativeWindow")
	title, _ := syscall.UTF16PtrFromString("Кошки-Крошки — защита кошачьего королевства v14")
	cursor, _, _ := user32.NewProc("LoadCursorW").Call(0, 32512)
	wc := WNDCLASSEX{CbSize: uint32(unsafe.Sizeof(WNDCLASSEX{})), Style: 0x0002 | 0x0001, LpfnWndProc: wndProcCallback, HInstance: instance, HCursor: cursor, HbrBackground: 0, LpszClassName: className}
	if r, _, _ := pRegisterClassEx.Call(uintptr(unsafe.Pointer(&wc))); r == 0 {
		writeStartupLog("RegisterClassExW failed; last error=%d", getLastError())
		showStartupError("Не удалось создать класс игрового окна.")
		return
	}
	// The virtual scene is 1600x900. Use its native client size on a normal
	// desktop, but fit the complete window to smaller laptop displays instead
	// of opening with a clipped title bar or inaccessible bottom controls.
	screenW, _, _ := pGetSystemMetrics.Call(0)
	screenH, _, _ := pGetSystemMetrics.Call(1)
	targetW, targetH := ScreenW, ScreenH
	if screenW > 0 && screenH > 0 {
		maxClientW := int(screenW) - 80
		maxClientH := int(screenH) - 130
		if maxClientW < 720 {
			maxClientW = 720
		}
		if maxClientH < 480 {
			maxClientH = 480
		}
		scale := math.Min(1, math.Min(float64(maxClientW)/float64(ScreenW), float64(maxClientH)/float64(ScreenH)))
		targetW, targetH = int(float64(ScreenW)*scale), int(float64(ScreenH)*scale)
	}
	client := RECT{Left: 0, Top: 0, Right: int32(targetW), Bottom: int32(targetH)}
	if r, _, _ := pAdjustWindowRectEx.Call(uintptr(unsafe.Pointer(&client)), WS_OVERLAPPEDWINDOW, 0, 0); r == 0 {
		writeStartupLog("AdjustWindowRectEx failed; using safe fallback; last error=%d", getLastError())
		client = RECT{Left: 0, Top: 0, Right: int32(targetW + 16), Bottom: int32(targetH + 39)}
	}
	w := int(client.Right - client.Left)
	h := int(client.Bottom - client.Top)
	x, y := 80, 40
	if screenW > 0 && screenH > 0 {
		x = (int(screenW) - w) / 2
		y = (int(screenH) - h) / 2
		if x < 8 {
			x = 8
		}
		if y < 8 {
			y = 8
		}
	}
	app.Wnd, _, _ = pCreateWindowEx.Call(0, uintptr(unsafe.Pointer(className)), uintptr(unsafe.Pointer(title)), WS_OVERLAPPEDWINDOW, uintptr(int32(x)), uintptr(int32(y)), uintptr(w), uintptr(h), 0, 0, instance, 0)
	if app.Wnd == 0 {
		writeStartupLog("CreateWindowExW failed; last error=%d", getLastError())
		showStartupError("Не удалось создать игровое окно Windows.")
		return
	}
	writeStartupLog("Окно создано; показываю экран загрузки")
	app.Loading = true
	app.LoadTotal = 4 + 6*(CatAnimFrames+3) + 1 + 8 + 5*DogAnimFrames // maps + cat frames/cards + mage icon + menu portraits + dogs
	pShowWindow.Call(app.Wnd, SW_SHOW)
	pInvalidateRect.Call(app.Wnd, 0, 0)
	pUpdateWindow.Call(app.Wnd)
	loadStarted := time.Now()
	if !app.loadAssets() {
		writeStartupLog("Критическая ошибка загрузки игровых ресурсов")
		showStartupError("Не удалось загрузить часть ресурсов игры.\nПодробности: %APPDATA%\\KoshkiKroshki\\startup.log")
		pDestroyWindow.Call(app.Wnd)
		return
	}
	app.Loading = false
	writeStartupLog("Ресурсы загружены за %s; %d изображений", time.Since(loadStarted).Round(time.Millisecond), app.LoadDone)
	pInvalidateRect.Call(app.Wnd, 0, 0)
	pUpdateWindow.Call(app.Wnd)
	// A 60 FPS presentation loop reduces visible stepping between pixel-animation frames.
	// The renderer remains double-buffered and uses pre-sized sprites to keep the workload bounded.
	if r, _, _ := pSetTimer.Call(app.Wnd, 1, 16, 0); r == 0 {
		writeStartupLog("SetTimer failed; game loop cannot start")
		showStartupError("Не удалось запустить игровой цикл Windows.\nПодробности записаны в startup.log.")
		pDestroyWindow.Call(app.Wnd)
		return
	}
	writeStartupLog("Игровой цикл запущен; client=%dx%d; timer=16ms", app.ClientW, app.ClientH)
	var msg MSG
	for {
		r, _, _ := pGetMessage.Call(uintptr(unsafe.Pointer(&msg)), 0, 0, 0)
		if int32(r) == -1 {
			writeStartupLog("GetMessageW failed; message loop stopped")
			break
		}
		if r == 0 {
			break
		}
		pTranslateMessage.Call(uintptr(unsafe.Pointer(&msg)))
		pDispatchMessage.Call(uintptr(unsafe.Pointer(&msg)))
	}
	app.cleanup()
}

func safeWndProc(hwnd uintptr, msg uint32, wParam, lParam uintptr) (ret uintptr) {
	defer func() {
		if r := recover(); r != nil {
			writeStartupLog("PANIC in window procedure (message 0x%X): %v", msg, r)
			// Stop the timer before showing a diagnostic dialog so a repeated
			// paint/update panic cannot spawn a flashing stack of message boxes.
			if app != nil && !app.FatalShown {
				app.FatalShown = true
				pKillTimer.Call(app.Wnd, 1)
				showStartupError(fmt.Sprintf("Ошибка игрового окна (0x%X).\nПодробности записаны в startup.log.\n\n%v", msg, r))
			}
			ret = 0
		}
	}()
	return wndProc(hwnd, msg, wParam, lParam)
}

func wndProc(hwnd uintptr, msg uint32, wParam, lParam uintptr) uintptr {
	if app == nil {
		r, _, _ := pDefWindowProc.Call(hwnd, uintptr(msg), wParam, lParam)
		return r
	}
	switch msg {
	case WM_SIZE:
		var r RECT
		pGetClientRect.Call(hwnd, uintptr(unsafe.Pointer(&r)))
		app.ClientW = int(r.Right - r.Left)
		app.ClientH = int(r.Bottom - r.Top)
		return 0
	case WM_TIMER:
		if app.FatalShown {
			return 0
		}
		now := time.Now()
		dt := now.Sub(app.LastFrame).Seconds()
		app.LastFrame = now
		app.Game.Update(dt)
		pInvalidateRect.Call(hwnd, 0, 0)
		return 0
	case WM_ERASEBKGND:
		return 1
	case WM_PAINT:
		var ps PAINTSTRUCT
		hdc, _, _ := pBeginPaint.Call(hwnd, uintptr(unsafe.Pointer(&ps)))
		if hdc != 0 {
			app.paint(hdc)
			pEndPaint.Call(hwnd, uintptr(unsafe.Pointer(&ps)))
		}
		return 0
	case WM_LBUTTONDOWN:
		pSetCapture.Call(hwnd)
		x := int16(uint16(lParam))
		y := int16(uint16(lParam >> 16))
		app.mouseDown(float64(x), float64(y))
		return 0
	case WM_MOUSEMOVE:
		x := int16(uint16(lParam))
		y := int16(uint16(lParam >> 16))
		app.mouseMove(float64(x), float64(y))
		return 0
	case WM_LBUTTONUP:
		pReleaseCapture.Call()
		x := int16(uint16(lParam))
		y := int16(uint16(lParam >> 16))
		app.mouseUp(float64(x), float64(y))
		return 0
	case WM_KEYDOWN:
		switch wParam {
		case VK_ESCAPE:
			if app.Game.Mode == ModeGame {
				app.Game.Paused = !app.Game.Paused
			} else if app.Game.Mode == ModeSettings || app.Game.Mode == ModeCodex {
				app.Game.Mode = app.Game.SettingsReturn
			} else {
				app.Game.Mode = ModeMenu
			}
		case VK_SPACE:
			if app.Game.Mode == ModeGame && !app.Game.Paused {
				app.Game.StartWave()
			}
		case VK_F11:
			app.toggleFullscreen()
		default:
			if app.Game.Mode == ModeGame && wParam >= 49 && wParam <= 54 {
				app.Game.SelectedType = int(wParam - 49)
				app.Game.SelectedTower = -1
			}
		}
		return 0
	case WM_CLOSE:
		if app.Game != nil {
			app.Game.Save.Sound = app.Game.SoundEnabled
			app.Game.Save.Music = app.Game.MusicEnabled
			app.Game.SaveSave()
		}
		pKillTimer.Call(hwnd, 1)
		app.stopMusic()
		pDestroyWindow.Call(hwnd)
		return 0
	case WM_DESTROY:
		pPostQuitMessage.Call(0)
		return 0
	}
	r, _, _ := pDefWindowProc.Call(hwnd, uintptr(msg), wParam, lParam)
	return r
}

func (a *App) loadAssets() bool {
	// Load only exact-size runtime bitmaps. The former build loaded every 512px
	// master sprite into a GDI device context and then scaled it every frame;
	// that increased startup memory and caused visible softness/stutter.
	missing := 0
	load := func(name string) {
		if a.Images[name] != nil {
			return
		}
		a.LoadLabel = name
		b := a.makeBitmap(name)
		if b == nil {
			writeStartupLog("Не удалось загрузить изображение %s", name)
			missing++
		} else {
			a.Images[name] = b
		}
		a.LoadDone++
		// Let Windows paint progress periodically instead of leaving a blank,
		// apparently frozen window while the embedded artwork is decoded.
		if a.LoadDone%8 == 0 || a.LoadDone == a.LoadTotal {
			pInvalidateRect.Call(a.Wnd, 0, 0)
			pUpdateWindow.Call(a.Wnd)
		}
	}
	for _, n := range []string{"menu_background.png", "map_greendale.png", "map_moonvale.png", "map_frosthollow.png"} {
		load(n)
	}
	cats := []string{"archer", "cannon", "mage", "guard", "bomber", "medic"}
	for _, cat := range cats {
		for frame := 0; frame < CatAnimFrames; frame++ {
			for _, size := range []int{148} {
				load(fmt.Sprintf("cat_%s_%d_%dx%d.png", cat, frame, size, size))
			}
		}
		for _, size := range []string{"78x75", "96x96", "145x145"} {
			load(fmt.Sprintf("cat_%s_0_%s.png", cat, size))
		}
	}
	load("cat_mage_0_70x70.png")
	for frame := 0; frame < 4; frame++ {
		load(fmt.Sprintf("cat_archer_%d_350x350.png", frame))
		load(fmt.Sprintf("cat_mage_%d_260x260.png", frame))
	}
	dogSizes := map[string]int{"puppy": 152, "runner": 143, "bulldog": 193, "doberman": 165, "boss": 238}
	for dog, size := range dogSizes {
		for frame := 0; frame < DogAnimFrames; frame++ {
			load(fmt.Sprintf("dog_%s_%d_%dx%d.png", dog, frame, size, size))
		}
	}
	if b, err := assetFS.ReadFile("assets/music.wav"); err == nil {
		a.MusicData = b
	} else {
		writeStartupLog("Не удалось загрузить music.wav: %v", err)
	}
	if b, err := assetFS.ReadFile("assets/click.wav"); err == nil {
		a.SoundData = b
	} else {
		writeStartupLog("Не удалось загрузить click.wav: %v", err)
	}
	if icon, err := assetFS.ReadFile("assets/game_icon.ico"); err == nil {
		iconPath := filepath.Join(os.TempDir(), "koshki-kroshki-icon.ico")
		if os.WriteFile(iconPath, icon, 0600) == nil {
			path, _ := syscall.UTF16PtrFromString(iconPath)
			a.Icon, _, _ = pLoadImage.Call(0, uintptr(unsafe.Pointer(path)), 1, 0, 0, 0x0010)
			if a.Icon != 0 {
				pSendMessage.Call(a.Wnd, WM_SETICON, 1, a.Icon)
				pSendMessage.Call(a.Wnd, WM_SETICON, 0, a.Icon)
			}
		}
	}
	// Music is not started during startup. The user can enable it in Settings.
	var r RECT
	pGetClientRect.Call(a.Wnd, uintptr(unsafe.Pointer(&r)))
	a.ClientW = int(r.Right)
	a.ClientH = int(r.Bottom)
	return missing == 0
}

func (a *App) makeBitmap(name string) *Bitmap {
	data, err := assetFS.ReadFile("assets/" + name)
	if err != nil {
		return nil
	}
	img, _, err := image.Decode(bytes.NewReader(data))
	if err != nil {
		return nil
	}
	rgba := image.NewRGBA(img.Bounds())
	draw.Draw(rgba, rgba.Bounds(), img, image.Point{}, draw.Src)
	w, h := rgba.Bounds().Dx(), rgba.Bounds().Dy()
	mem, _, _ := pCreateCompatibleDC.Call(0)
	bmi := BITMAPINFO{Header: BITMAPINFOHEADER{Size: uint32(unsafe.Sizeof(BITMAPINFOHEADER{})), Width: int32(w), Height: int32(-h), Planes: 1, BitCount: 32, Compression: BI_RGB, SizeImage: uint32(w * h * 4)}}
	var bits unsafe.Pointer
	hbmp, _, _ := pCreateDIBSection.Call(mem, uintptr(unsafe.Pointer(&bmi)), DIB_RGB_COLORS, uintptr(unsafe.Pointer(&bits)), 0, 0)
	if hbmp == 0 || bits == nil {
		pDeleteDC.Call(mem)
		return nil
	}
	pCreate := unsafe.Slice((*byte)(bits), w*h*4)
	for y := 0; y < h; y++ {
		for x := 0; x < w; x++ {
			off := (y*w + x) * 4
			i := rgba.PixOffset(x, y)
			// image.RGBA stores premultiplied channels already. Do not multiply
			// by alpha a second time: AlphaBlend expects premultiplied BGRA.
			pCreate[off+0] = rgba.Pix[i+2]
			pCreate[off+1] = rgba.Pix[i+1]
			pCreate[off+2] = rgba.Pix[i+0]
			pCreate[off+3] = rgba.Pix[i+3]
		}
	}
	pSelectObject.Call(mem, hbmp)
	return &Bitmap{DC: mem, Handle: hbmp, W: w, H: h, Name: name}
}

func (a *App) cleanup() {
	if a.Icon != 0 {
		pDestroyIcon.Call(a.Icon)
	}
	for _, b := range a.Images {
		if b != nil {
			pDeleteDC.Call(b.DC)
			pDeleteObject.Call(b.Handle)
		}
	}
	for _, f := range a.Fonts {
		pDeleteObject.Call(f)
	}
	if a.BackDC != 0 {
		if a.OldBack != 0 {
			pSelectObject.Call(a.BackDC, a.OldBack)
		}
		if a.BackBmp != 0 {
			pDeleteObject.Call(a.BackBmp)
		}
		pDeleteDC.Call(a.BackDC)
	}
	if a.PresentDC != 0 {
		if a.PresentOld != 0 {
			pSelectObject.Call(a.PresentDC, a.PresentOld)
		}
		if a.PresentBmp != 0 {
			pDeleteObject.Call(a.PresentBmp)
		}
		pDeleteDC.Call(a.PresentDC)
	}
}

func (a *App) ensurePresentBuffer(target uintptr) bool {
	if a.ClientW < 1 || a.ClientH < 1 {
		return false
	}
	if a.PresentDC != 0 && a.PresentBmp != 0 && a.PresentW == a.ClientW && a.PresentH == a.ClientH {
		return true
	}
	if a.PresentDC != 0 {
		if a.PresentOld != 0 {
			pSelectObject.Call(a.PresentDC, a.PresentOld)
		}
		if a.PresentBmp != 0 {
			pDeleteObject.Call(a.PresentBmp)
		}
		pDeleteDC.Call(a.PresentDC)
		a.PresentDC, a.PresentBmp, a.PresentOld = 0, 0, 0
	}
	a.PresentDC, _, _ = pCreateCompatibleDC.Call(target)
	a.PresentBmp, _, _ = pCreateCompatibleBitmap.Call(target, uintptr(a.ClientW), uintptr(a.ClientH))
	if a.PresentDC == 0 || a.PresentBmp == 0 {
		writeStartupLog("Не удалось создать буфер вывода %dx%d; dc=%#x bitmap=%#x; last error=%d", a.ClientW, a.ClientH, a.PresentDC, a.PresentBmp, getLastError())
		if a.PresentDC != 0 && a.PresentBmp == 0 {
			pDeleteDC.Call(a.PresentDC)
			a.PresentDC = 0
		}
		return false
	}
	a.PresentOld, _, _ = pSelectObject.Call(a.PresentDC, a.PresentBmp)
	a.PresentW, a.PresentH = a.ClientW, a.ClientH
	return true
}

func (a *App) paint(target uintptr) {
	if a.ClientW < 1 || a.ClientH < 1 {
		return
	}
	if a.BackDC == 0 {
		a.BackDC, _, _ = pCreateCompatibleDC.Call(target)
		a.BackBmp, _, _ = pCreateCompatibleBitmap.Call(target, ScreenW, ScreenH)
		if a.BackDC == 0 || a.BackBmp == 0 {
			writeStartupLog("Не удалось создать игровой буфер; dc=%#x bitmap=%#x; last error=%d", a.BackDC, a.BackBmp, getLastError())
			if !a.FatalShown {
				a.FatalShown = true
				showStartupError("Не удалось создать графический буфер.\nПодробности записаны в startup.log.")
			}
			return
		}
		a.OldBack, _, _ = pSelectObject.Call(a.BackDC, a.BackBmp)
	}
	if !a.ensurePresentBuffer(target) {
		return
	}
	// Compose the complete frame and letterbox in memory first. The visible
	// window is updated by one BitBlt only; never clear it before drawing.
	a.render(a.BackDC)
	a.fill(a.PresentDC, 0, 0, a.ClientW, a.ClientH, color(14, 17, 24))
	pSetStretchMode := gdi32.NewProc("SetStretchBltMode")
	// COLORONCOLOR preserves crisp pixel edges when the logical 1600x900 frame
	// is fitted to a smaller laptop or monitor. HALFTONE softened every sprite.
	pSetStretchMode.Call(a.PresentDC, 3)
	scale := math.Min(float64(a.ClientW)/ScreenW, float64(a.ClientH)/ScreenH)
	dw, dh := int(float64(ScreenW)*scale), int(float64(ScreenH)*scale)
	offX, offY := (a.ClientW-dw)/2, (a.ClientH-dh)/2
	pStretchBlt.Call(a.PresentDC, uintptr(offX), uintptr(offY), uintptr(dw), uintptr(dh), a.BackDC, 0, 0, ScreenW, ScreenH, SRCCOPY)
	pBitBlt.Call(target, 0, 0, uintptr(a.ClientW), uintptr(a.ClientH), a.PresentDC, 0, 0, SRCCOPY)
}

func (a *App) drawOpaqueImage(dc uintptr, name string, x, y, w, h int) {
	b := a.Images[name]
	if b == nil {
		return
	}
	// The landscape PNGs are fully opaque. BitBlt avoids a needless per-pixel
	// alpha blend of 1.44 million pixels on every frame.
	if w == b.W && h == b.H {
		pBitBlt.Call(dc, uintptr(x), uintptr(y), uintptr(w), uintptr(h), b.DC, 0, 0, SRCCOPY)
		return
	}
	pSetStretchBltMode.Call(dc, 3) // COLORONCOLOR keeps pixel-art map thumbnails crisp
	pSetBrushOrgEx.Call(dc, 0, 0, 0)
	pStretchBlt.Call(dc, uintptr(x), uintptr(y), uintptr(w), uintptr(h), b.DC, 0, 0, uintptr(b.W), uintptr(b.H), SRCCOPY)
}

func (a *App) drawImage(dc uintptr, name string, x, y, w, h int) {
	// Prefer pre-rasterised, exact-size variants. Transparent PNG scaling in
	// legacy GDI AlphaBlend is not consistently filtered on all Windows GPUs;
	// drawing a Lanczos-resampled bitmap 1:1 keeps character edges clean.
	variant := strings.TrimSuffix(name, ".png") + fmt.Sprintf("_%dx%d.png", w, h)
	b := a.Images[variant]
	if b == nil {
		b = a.makeBitmap(variant)
		if b != nil {
			a.Images[variant] = b
		}
	}
	if b == nil {
		b = a.Images[name]
	}
	if b == nil {
		return
	}
	if b.W == w && b.H == h {
		pAlphaBlend.Call(dc, uintptr(x), uintptr(y), uintptr(w), uintptr(h), b.DC, 0, 0, uintptr(w), uintptr(h), uintptr(0x01FF0000))
		return
	}
	pSetStretchBltMode.Call(dc, 3) // nearest-neighbour fallback keeps pixel edges crisp
	pSetBrushOrgEx.Call(dc, 0, 0, 0)
	pAlphaBlend.Call(dc, uintptr(x), uintptr(y), uintptr(w), uintptr(h), b.DC, 0, 0, uintptr(b.W), uintptr(b.H), uintptr(0x01FF0000))
}

func color(r, g, b byte) uintptr { return uintptr(uint32(r) | uint32(g)<<8 | uint32(b)<<16) }
func (a *App) fill(dc uintptr, x, y, w, h int, c uintptr) {
	if w <= 0 || h <= 0 {
		return
	}
	br, _, _ := pCreateSolidBrush.Call(c)
	rc := RECT{int32(x), int32(y), int32(x + w), int32(y + h)}
	pFillRect.Call(dc, uintptr(unsafe.Pointer(&rc)), br)
	pDeleteObject.Call(br)
}
func (a *App) round(dc uintptr, x, y, w, h, r int, fill, border uintptr, thick int) {
	pen, _, _ := pCreatePen.Call(0, uintptr(thick), border)
	brush, _, _ := pCreateSolidBrush.Call(fill)
	oldp, _, _ := pSelectObject.Call(dc, pen)
	oldb, _, _ := pSelectObject.Call(dc, brush)
	pRoundRect.Call(dc, uintptr(x), uintptr(y), uintptr(x+w), uintptr(y+h), uintptr(r), uintptr(r))
	pSelectObject.Call(dc, oldp)
	pSelectObject.Call(dc, oldb)
	pDeleteObject.Call(pen)
	pDeleteObject.Call(brush)
}
func (a *App) rect(dc uintptr, x, y, w, h int, fill, border uintptr, thick int) {
	pen, _, _ := pCreatePen.Call(0, uintptr(thick), border)
	brush, _, _ := pCreateSolidBrush.Call(fill)
	oldp, _, _ := pSelectObject.Call(dc, pen)
	oldb, _, _ := pSelectObject.Call(dc, brush)
	pRectangle.Call(dc, uintptr(x), uintptr(y), uintptr(x+w), uintptr(y+h))
	pSelectObject.Call(dc, oldp)
	pSelectObject.Call(dc, oldb)
	pDeleteObject.Call(pen)
	pDeleteObject.Call(brush)
}
func (a *App) ellipse(dc uintptr, x, y, w, h int, fill, border uintptr, thick int) {
	pen, _, _ := pCreatePen.Call(0, uintptr(thick), border)
	brush, _, _ := pCreateSolidBrush.Call(fill)
	oldp, _, _ := pSelectObject.Call(dc, pen)
	oldb, _, _ := pSelectObject.Call(dc, brush)
	pEllipse.Call(dc, uintptr(x), uintptr(y), uintptr(x+w), uintptr(y+h))
	pSelectObject.Call(dc, oldp)
	pSelectObject.Call(dc, oldb)
	pDeleteObject.Call(pen)
	pDeleteObject.Call(brush)
}
func (a *App) line(dc uintptr, x1, y1, x2, y2 int, c uintptr, thick int) {
	pen, _, _ := pCreatePen.Call(0, uintptr(thick), c)
	old, _, _ := pSelectObject.Call(dc, pen)
	pMoveToEx.Call(dc, uintptr(x1), uintptr(y1), 0)
	pLineTo.Call(dc, uintptr(x2), uintptr(y2))
	pSelectObject.Call(dc, old)
	pDeleteObject.Call(pen)
}
func (a *App) polygon(dc uintptr, pts []POINT, fill, border uintptr, thick int) {
	if len(pts) < 3 {
		return
	}
	pen, _, _ := pCreatePen.Call(0, uintptr(thick), border)
	br, _, _ := pCreateSolidBrush.Call(fill)
	op, _, _ := pSelectObject.Call(dc, pen)
	ob, _, _ := pSelectObject.Call(dc, br)
	pPolygon.Call(dc, uintptr(unsafe.Pointer(&pts[0])), uintptr(len(pts)))
	pSelectObject.Call(dc, op)
	pSelectObject.Call(dc, ob)
	pDeleteObject.Call(pen)
	pDeleteObject.Call(br)
}

func (a *App) getFont(size int, bold bool) uintptr {
	key := fmt.Sprintf("%d_%t", size, bold)
	if f := a.Fonts[key]; f != 0 {
		return f
	}
	weight := uintptr(FW_NORMAL)
	if bold {
		weight = FW_BOLD
	}
	faceName := "Segoe UI"
	if size >= 32 {
		faceName = "Georgia"
	}
	face, _ := syscall.UTF16PtrFromString(faceName)
	f, _, _ := pCreateFont.Call(uintptr(^uint(size-1)+1), 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, 5, 0, uintptr(unsafe.Pointer(face)))
	a.Fonts[key] = f
	return f
}
func (a *App) text(dc uintptr, s string, x, y, w, h, size int, c uintptr, bold bool, align uint32) {
	if s == "" {
		return
	}
	u, err := syscall.UTF16FromString(s)
	if err != nil {
		return
	}
	f := a.getFont(size, bold)
	old, _, _ := pSelectObject.Call(dc, f)
	pSetBkMode.Call(dc, TRANSPARENT)
	pSetTextColor.Call(dc, c)
	rc := RECT{int32(x), int32(y), int32(x + w), int32(y + h)}
	flags := uintptr(align | DT_NOPREFIX)
	pDrawText.Call(dc, uintptr(unsafe.Pointer(&u[0])), uintptr(len(u)-1), uintptr(unsafe.Pointer(&rc)), flags)
	pSelectObject.Call(dc, old)
}
func (a *App) panel(dc uintptr, x, y, w, h int) {
	a.round(dc, x+5, y+7, w, h, 18, color(22, 30, 29), color(11, 18, 19), 2)
	a.round(dc, x, y, w, h, 18, color(43, 50, 44), color(213, 169, 99), 2)
	a.round(dc, x+7, y+7, w-14, h-14, 13, color(34, 41, 38), color(107, 98, 75), 1)
}
func (a *App) button(dc uintptr, s string, x, y, w, h int, hover, enabled bool, small bool) {
	bg := color(81, 63, 54)
	if !enabled {
		bg = color(62, 59, 57)
	} else if hover {
		bg = color(142, 94, 58)
	}
	border := color(222, 177, 106)
	if !enabled {
		border = color(105, 98, 90)
	}
	a.round(dc, x, y, w, h, 12, bg, border, 2)
	a.line(dc, x+13, y+8, x+w-13, y+8, color(245, 207, 144), 1)
	c := color(250, 237, 210)
	if !enabled {
		c = color(143, 136, 127)
	}
	size := 21
	if small {
		size = 17
	}
	a.text(dc, s, x+5, y+2, w-10, h-4, size, c, true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
}
func (a *App) star(dc uintptr, cx, cy, radius int, c uintptr) {
	pts := make([]POINT, 10)
	for i := 0; i < 10; i++ {
		r := float64(radius)
		if i%2 == 1 {
			r *= 0.43
		}
		ang := -math.Pi/2 + float64(i)*math.Pi/5
		pts[i] = POINT{int32(float64(cx) + math.Cos(ang)*r), int32(float64(cy) + math.Sin(ang)*r)}
	}
	a.polygon(dc, pts, c, color(121, 82, 43), 2)
}

func (a *App) paw(dc uintptr, x, y, s int, c uintptr) {
	a.ellipse(dc, x+s/3, y+s/3, s/3, s/3, c, c, 1)
	a.ellipse(dc, x+s/9, y+s/12, s/5, s/5, c, c, 1)
	a.ellipse(dc, x+s/3, y, s/5, s/5, c, c, 1)
	a.ellipse(dc, x+s*5/9, y+s/10, s/5, s/5, c, c, 1)
	a.ellipse(dc, x+s*7/9, y+s/3, s/5, s/5, c, c, 1)
}

func (a *App) render(dc uintptr) {
	if a.Loading {
		a.drawLoadingScreen(dc)
		return
	}
	g := a.Game
	mapName := []string{"map_greendale.png", "map_moonvale.png", "map_frosthollow.png"}[min(max(g.Mission, 0), 2)]
	if g.Mode == ModeMenu {
		mapName = "menu_background.png"
	} else if g.Mode == ModeCampaign || g.Mode == ModeSettings || g.Mode == ModeCodex {
		mapName = "map_greendale.png"
	}
	a.drawOpaqueImage(dc, mapName, 0, 0, ScreenW, ScreenH)
	switch g.Mode {
	case ModeMenu:
		a.drawMenu(dc)
	case ModeCampaign:
		a.drawCampaign(dc)
	case ModeGame:
		a.drawGame(dc)
	case ModeResult:
		a.drawResult(dc)
	case ModeSettings:
		a.drawSettings(dc)
	case ModeCodex:
		a.drawCodex(dc)
	}
	if g.ToastTimer > 0 && g.Toast != "" {
		a.round(dc, 410, 112, 780, 48, 14, color(35, 31, 34), color(219, 180, 118), 2)
		a.text(dc, g.Toast, 425, 114, 750, 44, 19, color(255, 235, 194), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
	}
}

func (a *App) drawLoadingScreen(dc uintptr) {
	a.fill(dc, 0, 0, ScreenW, ScreenH, color(27, 31, 39))
	// Calm, restrained loading screen in the same warm kingdom palette.
	a.ellipse(dc, 1095, 120, 310, 310, color(50, 67, 63), color(50, 67, 63), 1)
	a.ellipse(dc, 1095, 120, 248, 248, color(57, 78, 70), color(57, 78, 70), 1)
	a.round(dc, 155, 205, 920, 500, 28, color(40, 39, 43), color(193, 151, 100), 2)
	a.paw(dc, 220, 265, 76, color(224, 178, 101))
	a.text(dc, "КОШКИ-КРОШКИ", 325, 255, 660, 82, 52, color(255, 239, 211), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.text(dc, "ЗАЩИТА КОШАЧЬЕГО КОРОЛЕВСТВА", 330, 340, 620, 35, 18, color(226, 182, 111), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.text(dc, "Готовим крепость и собираем отряд…", 220, 475, 770, 42, 24, color(238, 224, 201), false, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	x, y, w, h := 220, 555, 770, 22
	a.round(dc, x, y, w, h, 11, color(26, 29, 34), color(105, 88, 70), 1)
	progress := 0.0
	if a.LoadTotal > 0 {
		progress = math.Min(1, float64(a.LoadDone)/float64(a.LoadTotal))
	}
	fillW := int(float64(w-8) * progress)
	if fillW > 0 {
		a.round(dc, x+4, y+4, fillW, h-8, 8, color(204, 151, 76), color(204, 151, 76), 1)
	}
	status := fmt.Sprintf("Загрузка ресурсов  %d / %d", a.LoadDone, a.LoadTotal)
	a.text(dc, status, x, y+40, w, 30, 17, color(194, 179, 156), false, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.text(dc, "Пожалуйста, подождите завершения загрузки.", x, y+78, w, 28, 15, color(135, 132, 127), false, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
}

func (a *App) drawMenu(dc uintptr) {
	g := a.Game
	// A clean two-column title screen: all copy remains inside the left panel;
	// the right side is reserved for the heroes and the castle illustration.
	a.round(dc, 45, 48, 670, 804, 30, color(22, 24, 31), color(17, 18, 24), 3)
	a.round(dc, 55, 55, 650, 790, 26, color(42, 38, 41), color(220, 179, 116), 3)
	a.round(dc, 68, 68, 624, 764, 21, color(35, 35, 40), color(112, 85, 68), 1)
	// Brand mark and title.
	a.round(dc, 94, 92, 82, 82, 20, color(91, 66, 50), color(232, 191, 122), 2)
	a.paw(dc, 113, 109, 46, color(239, 195, 115))
	a.text(dc, "КОШКИ-КРОШКИ", 195, 88, 455, 62, 43, color(255, 239, 211), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.text(dc, "ОБОРОНА КОРОЛЕВСТВА", 198, 145, 420, 30, 17, color(226, 182, 111), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.line(dc, 95, 198, 664, 198, color(121, 92, 67), 2)
	a.text(dc, "СОБАКИ ИДУТ К КОШАЧЬЕМУ ЗАМКУ", 96, 220, 560, 34, 20, color(244, 225, 193), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.text(dc, "Собери отряд, расставь бойцов на пяти\nлиниях и не дай стае прорваться к воротам.\nКаждая кошка защищает королевство\nпо-своему.", 96, 264, 560, 122, 20, color(220, 208, 188), false, DT_LEFT|DT_WORDBREAK)
	buttons := []struct {
		s    string
		y    int
		kind int
	}{
		{"НОВАЯ КАМПАНИЯ", 416, 1},
		{"ПРОДОЛЖИТЬ ПРИКЛЮЧЕНИЕ", 480, 0},
		{"ОТРЯД И БЕСТИАРИЙ", 544, 0},
		{"НАСТРОЙКИ", 608, 0},
		{"ВЫЙТИ ИЗ ИГРЫ", 672, 2},
	}
	for i, b := range buttons {
		enabled := !(i == 1 && g.Save.Wins == 0)
		x, w, h := 96, 570, 52
		if b.kind == 2 {
			bg, edge := color(91, 48, 49), color(185, 104, 91)
			if a.hit(x, b.y, w, h) {
				bg, edge = color(125, 62, 58), color(229, 143, 111)
			}
			a.round(dc, x, b.y, w, h, 13, bg, edge, 2)
			a.line(dc, x+14, b.y+8, x+w-14, b.y+8, color(237, 177, 139), 1)
			a.text(dc, b.s, x+5, b.y+2, w-10, h-4, 20, color(255, 232, 215), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
		} else {
			a.button(dc, b.s, x, b.y, w, h, a.hit(x, b.y, w, h), enabled, false)
		}
	}
	a.line(dc, 96, 748, 666, 748, color(104, 84, 69), 1)
	a.text(dc, "3 ГЛАВЫ  •  12 ВОЛН  •  6 УНИКАЛЬНЫХ БОЙЦОВ", 96, 762, 570, 28, 14, color(174, 158, 139), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	// Hero side: no slogan or UI text crosses the panel boundary.
	a.round(dc, 821, 105, 650, 58, 18, color(43, 42, 45), color(210, 170, 111), 2)
	a.text(dc, "МЫ НЕ ПУСТИМ ИХ К МИСКЕ!", 842, 109, 608, 49, 25, color(255, 240, 212), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
	// Use different poses and scale hierarchy to make the heroes feel staged, not like icons.
	archerFrame := int(g.MenuPaw*4.0) % 4
	mageFrame := int(g.MenuPaw*3.2+1) % 4
	// The bundled showcase sprites are intentionally pre-rasterised at these
	// exact sizes. Using 300/220 here previously missed the embedded variants.
	a.drawImage(dc, fmt.Sprintf("cat_archer_%d.png", archerFrame), 865, 390, 350, 350)
	a.drawImage(dc, fmt.Sprintf("cat_mage_%d.png", mageFrame), 1250, 515, 260, 260)
	// Decorative stat markers anchored under the heroes.
	for i, item := range []struct{ title, value string }{{"ЛОКАЦИИ", "03"}, {"ВОЛНЫ", "12"}, {"БОЙЦЫ", "06"}} {
		x := 815 + i*222
		a.round(dc, x, 788, 202, 62, 13, color(45, 41, 42), color(173, 135, 91), 1)
		a.text(dc, item.value, x+12, 791, 54, 53, 24, color(241, 193, 111), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
		a.text(dc, item.title, x+70, 795, 120, 45, 15, color(225, 211, 186), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	}
}

func (a *App) drawCampaign(dc uintptr) {
	g := a.Game
	a.panel(dc, 95, 55, 1410, 785)
	a.paw(dc, 140, 95, 56, color(222, 170, 91))
	a.text(dc, "КАРТА КОРОЛЕВСТВА", 215, 85, 850, 62, 38, color(250, 233, 202), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.text(dc, "Выбери путь, который предстоит защитить.", 215, 150, 850, 40, 20, color(197, 181, 154), false, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.button(dc, "ВЫЙТИ ИЗ ИГРЫ", 1290, 88, 190, 52, a.hit(1290, 88, 190, 52), true, true)
	maps := []struct{ name, desc, img string }{
		{"Зелёные поля", "Первая осада. Научись расставлять бойцов.", "map_greendale.png"},
		{"Лунная долина", "Псы стали быстрее, а стая — злее.", "map_moonvale.png"},
		{"Ледяная крепость", "Финальная оборона. Здесь ждёт вожак.", "map_frosthollow.png"},
	}
	for i, m := range maps {
		x := 135 + i*465
		y := 240
		a.round(dc, x+5, y+7, 430, 480, 22, color(20, 21, 25), color(11, 12, 16), 2)
		a.round(dc, x, y, 430, 480, 22, color(53, 45, 41), color(202, 160, 103), 2)
		a.drawOpaqueImage(dc, m.img, x+12, y+12, 406, 228)
		a.text(dc, fmt.Sprintf("ГЛАВА %d", i+1), x+25, y+253, 380, 28, 16, color(223, 180, 109), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		a.text(dc, m.name, x+25, y+282, 380, 42, 27, color(255, 239, 210), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		a.text(dc, m.desc, x+25, y+325, 380, 50, 17, color(201, 187, 166), false, DT_LEFT|DT_WORDBREAK)
		unlocked := i <= g.Save.Unlocked
		if !unlocked {
			a.paw(dc, x+27, y+388, 26, color(128, 119, 108))
			a.text(dc, "ЗАКРЫТО", x+65, y+386, 150, 30, 18, color(158, 147, 130), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		} else {
			a.button(dc, "ВСТУПИТЬ В БОЙ", x+22, y+390, 386, 58, a.hit(x+22, y+390, 386, 58), true, false)		}
		stars := g.Save.Stars[i]
		starText := "☆☆☆"
		if stars == 1 {
			starText = "★☆☆"
		}
		if stars == 2 {
			starText = "★★☆"
		}
		if stars >= 3 {
			starText = "★★★"
		}
		a.text(dc, starText, x+20, y+448, 390, 26, 23, color(240, 190, 103), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
	}
	a.button(dc, "НАЗАД", 130, 785, 170, 44, a.hit(130, 785, 170, 44), true, true)
}

func (a *App) drawGame(dc uintptr) {
	g := a.Game
	// Pixel-grid deployment board. Every cell is a real placement target;
	// the castle stays on the LEFT and the dog gate stays on the RIGHT.
	a.text(dc, "КОШАЧЬЯ ОБОРОНА", 520, 105, 360, 28, 17, color(247, 235, 204), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
	a.text(dc, "КОТЫ  ←  ЗАЩИТА  →  СОБАКИ", 520, 132, 360, 21, 12, color(224, 214, 188), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)

	for lane := 0; lane < LaneCount; lane++ {
		y := int(LaneY[lane])
		// Row marker: a compact carved number, not a bulky circular badge.
		a.rect(dc, 184, y-15, 30, 30, color(73, 82, 62), color(39, 50, 45), 2)
		a.text(dc, fmt.Sprintf("%d", lane+1), 184, y-15, 30, 30, 16, color(241, 220, 174), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
		for col, xv := range TowerX {
			x := int(xv)
			occupied := false
			for _, t := range g.Towers {
				if t.Lane == lane && t.Col == col {
					occupied = true
					break
				}
			}
			hovered := false
			if g.SelectedType >= 0 || g.Dragging {
				if l, c, ok := a.boardCellAt(a.CursorX, a.CursorY); ok && l == lane && c == col {
					hovered = true
				}
			}
			fill, edge, inset := color(77, 104, 76), color(43, 62, 54), color(129, 154, 104)
			if occupied {
				fill, edge, inset = color(65, 87, 67), color(44, 58, 52), color(105, 126, 91)
			}
			if g.SelectedType >= 0 || g.Dragging {
				if !occupied {
					fill, edge, inset = color(89, 128, 84), color(42, 77, 58), color(178, 205, 125)
				}
			}
			if hovered {
				fill, edge, inset = color(129, 157, 88), color(247, 218, 132), color(255, 238, 183)
			}
			// Square corners and nested 1px frames make the board feel like pixel art.
			a.rect(dc, x-66, y-43, 132, 86, fill, edge, 3)
			a.rect(dc, x-60, y-37, 120, 74, fill, inset, 1)
			a.line(dc, x-56, y-33, x+55, y-33, color(212, 220, 157), 1)
			a.line(dc, x-56, y+32, x+55, y+32, color(49, 71, 54), 1)
			if !occupied && (g.SelectedType >= 0 || g.Dragging) {
				// A small plus-shaped pixel marker communicates an available cell.
				a.rect(dc, x-2, y-7, 4, 14, color(216, 226, 165), color(216, 226, 165), 1)
				a.rect(dc, x-7, y-2, 14, 4, color(216, 226, 165), color(216, 226, 165), 1)
			}
		}
	}

	// Towers are drawn over their tile pads. Selection uses four crisp corner
	// brackets around the actual character bounds rather than a muddy oval.
	for i := range g.Towers {
		t := &g.Towers[i]
		x, y := int(t.X), int(t.Y)
		if g.SelectedTower == t.ID {
			top, bottom := y-132, y+23
			left, right := x-78, x+78
			for _, sx := range []int{-1, 1} {
				for _, sy := range []int{-1, 1} {
					cx := x + sx*78
					cy := y + sy*155/2
					if sy < 0 {
						cy = top
					} else {
						cy = bottom
					}
					a.line(dc, cx, cy, cx-sx*17, cy, color(255, 224, 145), 4)
					a.line(dc, cx, cy, cx, cy-sy*17, color(255, 224, 145), 4)
				}
			}
			a.line(dc, left+18, top+1, right-18, top+1, color(240, 203, 124), 1)
			a.round(dc, x-26, y+27, 52, 16, 2, color(57, 78, 60), color(255, 224, 145), 2)
			a.text(dc, fmt.Sprintf("УР. %d", t.Level), x-25, y+27, 50, 16, 10, color(255, 238, 196), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
		}
		frame := int((g.GameTime*float64(CatIdleFPS) + float64(i)*0.42)) % CatIdleFrames
		size := 148
		spriteX, spriteY := x, y-size+20
		if t.Flash > 0 {
			progress := math.Max(0, math.Min(0.999, (0.48-t.Flash)/0.48))
			frame = CatIdleFrames + int(progress*CatAttackFrames)
		}
		name := fmt.Sprintf("cat_%s_%d.png", CatDefs[t.Type].Sprite, frame)
		a.drawImage(dc, name, spriteX-size/2, spriteY, size, size)
		if t.Flash > 0 {
			a.rect(dc, x+29, y-78, 5, 5, color(255, 231, 166), color(255, 231, 166), 1)
			a.rect(dc, x+39, y-91, 4, 4, color(255, 248, 216), color(255, 248, 216), 1)
		}
		if t.Level > 1 {
			for l := 0; l < t.Level; l++ {
				a.rect(dc, x-15+l*15, y+38, 7, 7, color(247, 193, 96), color(74, 54, 38), 1)
			}
		}
	}

	// Dogs face LEFT and run from the entry gate on the RIGHT toward the keep.
	for i := range g.Enemies {
		e := &g.Enemies[i]
		d := DogDefs[e.Kind]
		x, y := int(e.X), int(e.Y)
		frame := int(e.Anim) % DogAnimFrames
		w := int(184 * d.Scale)
		h := int(184 * d.Scale)
		if e.Kind == "boss" {
			w, h = 238, 238
		}
		a.drawImage(dc, fmt.Sprintf("dog_%s_%d.png", d.Sprite, frame), x-w/2, y-h+20, w, h)
		barW := int(72 * d.Scale)
		if e.Kind == "boss" {
			barW = 130
		}
		barY := y - int(115*d.Scale)
		if e.Kind == "boss" {
			barY = y - 178
		}
		a.rect(dc, x-barW/2, barY, barW, 9, color(43, 38, 39), color(37, 31, 33), 1)
		fill := int(float64(barW-4) * math.Max(0, e.HP/e.MaxHP))
		if fill > 0 {
			a.fill(dc, x-barW/2+2, barY+2, fill, 5, color(190, 66, 59))
		}
		if e.HitFlash > 0 {
			a.rect(dc, x-23, y-61, 5, 5, color(255, 237, 193), color(255, 237, 193), 1)
			a.rect(dc, x+18, y-79, 4, 4, color(255, 255, 236), color(255, 255, 236), 1)
			a.line(dc, x-7, y-84, x+5, y-96, color(255, 208, 124), 2)
		}
		if e.SlowTimer > 0 {
			a.rect(dc, x-24, y+9, 5, 5, color(174, 220, 247), color(174, 220, 247), 1)
			a.rect(dc, x+23, y+17, 5, 5, color(209, 239, 255), color(209, 239, 255), 1)
		}
	}

	// Shots travel RIGHT toward the dogs. Arrowheads and muzzle flashes point right.
	for _, p := range g.Projectiles {
		switch p.Kind {
		case "archer":
			a.line(dc, int(p.X-15), int(p.Y), int(p.X+15), int(p.Y), color(255, 219, 127), 3)
			a.polygon(dc, []POINT{{int32(p.X + 18), int32(p.Y)}, {int32(p.X + 7), int32(p.Y - 6)}, {int32(p.X + 7), int32(p.Y + 6)}}, color(245, 202, 119), color(139, 91, 42), 1)
		case "mage":
			a.rect(dc, int(p.X-9), int(p.Y-9), 18, 18, color(158, 120, 239), color(240, 224, 255), 2)
			a.rect(dc, int(p.X-3), int(p.Y-3), 6, 6, color(255, 255, 255), color(255, 255, 255), 1)
		case "cannon":
			a.rect(dc, int(p.X-9), int(p.Y-9), 18, 18, color(55, 51, 50), color(236, 190, 114), 2)
		case "bomber":
			a.rect(dc, int(p.X-11), int(p.Y-11), 22, 22, color(38, 39, 45), color(221, 171, 105), 2)
			a.line(dc, int(p.X+3), int(p.Y-10), int(p.X+11), int(p.Y-20), color(251, 181, 87), 2)
		}
	}

	// Square pixels for effects match the new sprite style and avoid soft circles.
	for _, p := range g.Particles {
		alpha := math.Max(0, math.Min(1, p.Life/p.MaxLife))
		size := int(3 + alpha*6)
		c := color(238, 207, 148)
		switch p.Kind {
		case "impact", "explosion":
			c = color(255, 159, 74)
		case "magic":
			c = color(173, 128, 245)
		case "heal":
			c = color(115, 223, 153)
		case "coin":
			c = color(250, 211, 97)
		case "muzzle":
			c = color(255, 223, 156)
		case "level":
			c = color(245, 203, 104)
		case "place":
			c = color(213, 198, 150)
		}
		a.fill(dc, int(p.X)-size/2, int(p.Y)-size/2, size, size, c)
	}

	// The carried cat snaps visually to the cursor but is committed only when
	// released inside a highlighted cell.
	if g.Dragging && g.SelectedType >= 0 && g.SelectedType < len(CatDefs) {
		name := fmt.Sprintf("cat_%s_0.png", CatDefs[g.SelectedType].Sprite)
		a.rect(dc, int(g.DragX)-41, int(g.DragY)-13, 82, 18, color(60, 75, 58), color(246, 207, 135), 2)
		a.drawImage(dc, name, int(g.DragX)-48, int(g.DragY)-102, 96, 96)
	}

	// Top HUD: compact resources, castle integrity, wave progress and controls.
	a.round(dc, 18, 16, 304, 68, 9, color(40, 35, 34), color(210, 165, 99), 2)
	a.paw(dc, 33, 26, 40, color(239, 185, 91))
	a.text(dc, fmt.Sprintf("%d", g.Coins), 85, 23, 100, 48, 31, color(255, 238, 199), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.round(dc, 337, 16, 205, 68, 9, color(40, 35, 34), color(210, 165, 99), 2)
	a.ellipse(dc, 352, 29, 39, 39, color(187, 66, 68), color(255, 218, 205), 2)
	a.text(dc, fmt.Sprintf("%d", int(g.CastleHP)), 401, 23, 110, 48, 30, color(255, 238, 199), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.text(dc, "ЗДОРОВЬЕ КРЕПОСТИ", 345, 3, 188, 12, 9, color(231, 207, 159), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
	a.round(dc, 652, 13, 310, 72, 9, color(40, 35, 34), color(210, 165, 99), 2)
	a.text(dc, fmt.Sprintf("ВОЛНА %d / %d", g.Wave, WavesPerMission), 669, 17, 276, 39, 23, color(255, 237, 202), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
	progress := 0.0
	if g.SpawnTotal > 0 {
		progress = float64(g.Spawned) / float64(g.SpawnTotal)
	}
	a.round(dc, 674, 59, 266, 13, 6, color(29, 28, 31), color(90, 72, 57), 1)
	if progress > 0 {
		a.round(dc, 676, 61, int(262*progress), 9, 4, color(211, 153, 73), color(211, 153, 73), 1)
	}
	a.button(dc, fmt.Sprintf("%gx", g.Speed), 1164, 20, 70, 53, a.hit(1164, 20, 70, 53), true, true)
	a.button(dc, func() string {
		if g.Paused {
			return "▶"
		}
		return "Ⅱ"
	}(), 1240, 20, 58, 53, a.hit(1240, 20, 58, 53), true, true)
	a.button(dc, "МЕНЮ", 1304, 20, 95, 53, a.hit(1304, 20, 95, 53), true, true)
	a.button(dc, "?", 1405, 20, 52, 53, a.hit(1405, 20, 52, 53), true, true)
	a.round(dc, 1463, 20, 119, 53, 8, color(102, 47, 49), color(204, 119, 105), 2)
	a.text(dc, "ВЫХОД", 1463, 18, 119, 54, 17, color(255, 232, 215), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)

	if g.Tutorial && g.TutorialStep < 3 {
		a.panel(dc, 22, 98, 385, 88)
		a.drawImage(dc, "cat_mage_0.png", 29, 104, 70, 70)
		msg := "Перетащи карточку Кота-лучника на свободную клетку."
		if g.TutorialStep == 1 {
			msg = "Отлично! Нажми «НАЧАТЬ ВОЛНУ» и останови собак."
		}
		a.text(dc, "СОВЕТ КОМАНДИРА", 108, 104, 280, 24, 15, color(230, 185, 111), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		a.text(dc, msg, 108, 130, 280, 48, 15, color(247, 234, 211), false, DT_LEFT|DT_WORDBREAK)
	}

	// Bottom deck: selection states have a bright two-pixel frame and clear price.
	a.round(dc, 15, 758, 1083, 128, 8, color(39, 34, 35), color(199, 154, 99), 2)
	for i, d := range CatDefs {
		x := 25 + i*178
		y := 768
		selected := g.SelectedType == i
		bg := color(62, 54, 52)
		border := color(138, 111, 86)
		if selected {
			bg = color(81, 91, 63)
			border = color(255, 218, 128)
		}
		a.rect(dc, x, y, 166, 107, bg, border, 3)
		if selected {
			a.line(dc, x+6, y+5, x+159, y+5, color(255, 242, 188), 2)
		}
		a.drawImage(dc, fmt.Sprintf("cat_%s_0.png", d.Sprite), x+9, y+8, 78, 75)
		a.text(dc, d.ShortName, x+88, y+14, 73, 30, 15, color(250, 235, 209), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		a.paw(dc, x+94, y+69, 20, color(235, 181, 82))
		priceColor := color(255, 229, 178)
		if g.Coins < int(d.Cost) {
			priceColor = color(162, 148, 129)
		}
		a.text(dc, fmt.Sprintf("%d", int(d.Cost)), x+117, y+69, 43, 24, 17, priceColor, true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	}

	// Detailed selected-character panel remains on the right, with a much cleaner frame.
	a.panel(dc, 1110, 758, 472, 128)
	if g.SelectedTower >= 0 && g.towerIndex(g.SelectedTower) >= 0 {
		idx := g.towerIndex(g.SelectedTower)
		t := g.Towers[idx]
		d := CatDefs[t.Type]
		a.text(dc, d.Name, 1127, 768, 225, 31, 22, color(255, 236, 202), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		a.text(dc, fmt.Sprintf("Уровень %d  •  %s", t.Level, d.Role), 1127, 800, 230, 27, 15, color(206, 187, 160), false, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		if t.Level < 3 {
			a.button(dc, fmt.Sprintf("УЛУЧШИТЬ  %d", 75+t.Level*70), 1370, 773, 190, 44, a.hit(1370, 773, 190, 44), g.Coins >= 75+t.Level*70, true)
		} else {
			a.button(dc, "МАКС. УРОВЕНЬ", 1370, 773, 190, 44, false, false, true)
		}
		value := int(d.Cost*0.58) + (t.Level-1)*42
		a.button(dc, fmt.Sprintf("ПРОДАТЬ  +%d", value), 1370, 828, 190, 42, a.hit(1370, 828, 190, 42), true, true)
	} else {
		a.text(dc, fmt.Sprintf("ГЛАВА %d  •  %s", g.Mission+1, []string{"Зелёные поля", "Лунная долина", "Ледяная крепость"}[g.Mission]), 1126, 765, 430, 25, 16, color(221, 179, 111), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		if g.WaveRunning {
			a.button(dc, "ВОЛНА ИДЁТ", 1126, 802, 196, 60, false, false, false)
		} else if g.Wave >= WavesPerMission {
			a.button(dc, "ВСЕ ВОЛНЫ", 1126, 802, 196, 60, false, false, false)
		} else {
			a.button(dc, func() string {
				if g.Wave == 0 {
					return "НАЧАТЬ ВОЛНУ"
				}
				return "СЛЕДУЮЩАЯ ВОЛНА"
			}(), 1126, 802, 196, 60, a.hit(1126, 802, 196, 60), true, false)
		}
		freezeText := "ЛЕДЯНАЯ ВОЛНА  90"
		if g.AbilityCooldown > 0 {
			freezeText = fmt.Sprintf("ПЕРЕЗАРЯДКА %.0f", g.AbilityCooldown)
		}
		a.button(dc, freezeText, 1337, 802, 222, 60, a.hit(1337, 802, 222, 60), g.AbilityCooldown <= 0 && g.Coins >= 90, true)
	}

	if g.Paused {
		a.fill(dc, 0, 0, ScreenW, ScreenH, color(18, 20, 25))
		a.panel(dc, 510, 260, 580, 390)
		a.text(dc, "ПАУЗА", 540, 290, 520, 70, 46, color(255, 234, 196), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
		a.button(dc, "ПРОДОЛЖИТЬ", 620, 390, 360, 58, a.hit(620, 390, 360, 58), true, false)
		a.button(dc, "В ГЛАВНОЕ МЕНЮ", 620, 462, 360, 55, a.hit(620, 462, 360, 55), true, false)
		a.button(dc, "ВЫХОД ИЗ ИГРЫ", 620, 532, 360, 55, a.hit(620, 532, 360, 55), true, false)
	}
}

func (a *App) drawResult(dc uintptr) {
	g := a.Game
	a.fill(dc, 0, 0, ScreenW, ScreenH, color(15, 18, 25))
	a.panel(dc, 375, 135, 850, 635)
	win := g.ResultStars > 0
	title := "КРЕПОСТЬ НЕ УСТОЯЛА"
	if win {
		title = "ПОБЕДА! КОРОЛЕВСТВО СПАСЕНО"
	}
	col := color(238, 192, 113)
	if !win {
		col = color(220, 123, 105)
	}
	a.text(dc, title, 415, 185, 770, 64, 34, col, true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
	if win {
		for i := 0; i < 3; i++ {
			c := color(91, 83, 74)
			if i < g.ResultStars {
				c = color(244, 190, 88)
			}
			a.star(dc, 683+i*110, 322, 31, c)
		}
		a.text(dc, fmt.Sprintf("Заработано: %d монет", g.Reward), 470, 390, 660, 48, 27, color(255, 237, 203), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
		a.text(dc, fmt.Sprintf("Прочность крепости: %d%%", int(g.CastleHP)), 470, 450, 660, 34, 20, color(205, 190, 165), false, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
		if g.Mission < MissionCount-1 {
			a.button(dc, "СЛЕДУЮЩАЯ ГЛАВА", 580, 555, 440, 64, a.hit(580, 555, 440, 64), true, false)
		} else {
			a.button(dc, "ВЕРНУТЬСЯ К КАРТЕ", 580, 555, 440, 64, a.hit(580, 555, 440, 64), true, false)
		}
	} else {
		a.text(dc, "Собаки прорвались к воротам. Попробуй другую расстановку бойцов.", 455, 320, 690, 65, 21, color(228, 211, 188), false, DT_CENTER|DT_WORDBREAK)
		a.button(dc, "ПОПРОБОВАТЬ СНОВА", 580, 470, 440, 64, a.hit(580, 470, 440, 64), true, false)
	}
	a.button(dc, "НА КАРТУ", 600, 650, 400, 55, a.hit(600, 650, 400, 55), true, false)
	a.button(dc, "ВЫХОД ИЗ ИГРЫ", 1290, 150, 190, 52, a.hit(1290, 150, 190, 52), true, true)
}

func (a *App) drawSettings(dc uintptr) {
	g := a.Game
	a.fill(dc, 0, 0, ScreenW, ScreenH, color(16, 19, 27))
	a.panel(dc, 350, 160, 900, 570)
	a.text(dc, "НАСТРОЙКИ", 390, 205, 820, 70, 42, color(255, 235, 197), true, DT_CENTER|DT_VCENTER|DT_SINGLELINE)
	a.button(dc, "ВЫХОД ИЗ ИГРЫ", 1290, 160, 190, 52, a.hit(1290, 160, 190, 52), true, true)
	a.text(dc, "Звук эффектов", 460, 330, 370, 52, 24, color(237, 221, 194), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.button(dc, func() string {
		if g.SoundEnabled {
			return "ВКЛЮЧЕН"
		}
		return "ВЫКЛЮЧЕН"
	}(), 850, 326, 280, 56, a.hit(850, 326, 280, 56), true, false)
	a.text(dc, "Музыка", 460, 430, 370, 52, 24, color(237, 221, 194), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.button(dc, func() string {
		if g.MusicEnabled {
			return "ВКЛЮЧЕНА"
		}
		return "ВЫКЛЮЧЕНА"
	}(), 850, 426, 280, 56, a.hit(850, 426, 280, 56), true, false)
	a.text(dc, "Оконный / полный экран", 460, 530, 370, 52, 24, color(237, 221, 194), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.button(dc, func() string {
		if a.Fullscreen {
			return "ПОЛНЫЙ ЭКРАН"
		}
		return "ОКОННЫЙ РЕЖИМ"
	}(), 850, 526, 280, 56, a.hit(850, 526, 280, 56), true, false)
	a.button(dc, "НАЗАД", 580, 635, 440, 58, a.hit(580, 635, 440, 58), true, false)
}
func (a *App) drawCodex(dc uintptr) {
	a.fill(dc, 0, 0, ScreenW, ScreenH, color(16, 19, 27))
	a.panel(dc, 100, 65, 1400, 770)
	a.text(dc, "КОШАЧИЙ ОТРЯД", 145, 92, 620, 58, 38, color(255, 235, 197), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
	a.button(dc, "ВЫХОД ИЗ ИГРЫ", 1280, 88, 190, 52, a.hit(1280, 88, 190, 52), true, true)
	for i, d := range CatDefs {
		x := 140 + (i%3)*445
		y := 190 + (i/3)*270
		a.round(dc, x, y, 410, 235, 18, color(52, 46, 43), color(169, 130, 87), 2)
		a.drawImage(dc, fmt.Sprintf("cat_%s_0.png", d.Sprite), x+14, y+35, 145, 145)
		a.text(dc, d.Name, x+160, y+25, 230, 39, 24, color(255, 235, 204), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		a.text(dc, d.Role, x+160, y+70, 230, 28, 16, color(224, 175, 102), true, DT_LEFT|DT_VCENTER|DT_SINGLELINE)
		a.text(dc, d.Description, x+160, y+107, 230, 95, 16, color(210, 196, 171), false, DT_LEFT|DT_WORDBREAK)
	}
	a.button(dc, "НАЗАД", 130, 770, 180, 48, a.hit(130, 770, 180, 48), true, true)
}

func (a *App) hit(x, y, w, h int) bool {
	return a.CursorX >= float64(x) && a.CursorX <= float64(x+w) && a.CursorY >= float64(y) && a.CursorY <= float64(y+h)
}
func (a *App) logicalPoint(x, y float64) (float64, float64) {
	if a.ClientW < 1 || a.ClientH < 1 {
		return x, y
	}
	scale := math.Min(float64(a.ClientW)/ScreenW, float64(a.ClientH)/ScreenH)
	offX := (float64(a.ClientW) - ScreenW*scale) / 2
	offY := (float64(a.ClientH) - ScreenH*scale) / 2
	return (x - offX) / scale, (y - offY) / scale
}
func (a *App) mouseDown(x, y float64) {
	lx, ly := a.logicalPoint(x, y)
	a.CursorX, a.CursorY = lx, ly
	g := a.Game
	switch g.Mode {
	case ModeMenu:
		if a.hit(96, 416, 570, 52) {
			g.Mode = ModeCampaign
			return
		}
		if a.hit(96, 480, 570, 52) && g.Save.Wins > 0 {
			g.Mode = ModeCampaign
			return
		}
		if a.hit(96, 544, 570, 52) {
			g.Mode = ModeCodex
			g.SettingsReturn = ModeMenu
			return
		}
		if a.hit(96, 608, 570, 52) {
			g.Mode = ModeSettings
			g.SettingsReturn = ModeMenu
			return
		}
		if a.hit(96, 672, 570, 52) {
			a.quitGame()
			return
		}
	case ModeCampaign:
		if a.hit(1290, 88, 190, 52) {
			a.quitGame()
			return
		}
		for i := 0; i < MissionCount; i++ {
			x := 135 + i*465 + 22
			if a.hit(x, 630, 386, 58) {
				if i <= g.Save.Unlocked {
					g.StartMission(i, i == 0 && g.Save.Wins == 0)
				}
				return
			}
		}
		if a.hit(130, 785, 170, 44) {
			g.Mode = ModeMenu
			return
		}
	case ModeGame:
		if g.Paused {
			if a.hit(620, 390, 360, 58) {
				g.Paused = false
				return
			}
			if a.hit(620, 462, 360, 55) {
				g.Mode = ModeMenu
				g.Paused = false
				g.SaveSave()
				return
			}
			if a.hit(620, 532, 360, 55) {
				a.quitGame()
				return
			}
			return
		}
		if a.hit(1164, 20, 70, 53) {
			if g.Speed == 1 {
				g.Speed = 2
			} else if g.Speed == 2 {
				g.Speed = 3
			} else {
				g.Speed = 1
			}
			return
		}
		if a.hit(1240, 20, 58, 53) {
			g.Paused = true
			return
		}
		if a.hit(1304, 20, 95, 53) {
			g.Paused = true
			return
		}
		if a.hit(1405, 20, 52, 53) {
			g.Mode = ModeCodex
			g.SettingsReturn = ModeGame
			return
		}
		if a.hit(1463, 20, 119, 53) {
			a.quitGame()
			return
		}
		if a.hit(1126, 802, 196, 60) && !g.WaveRunning && g.Wave < WavesPerMission {
			g.StartWave()
			a.playClick()
			if g.Tutorial {
				g.TutorialStep = 2
			}
			return
		}
		if a.hit(1337, 802, 222, 60) {
			g.UseFreeze()
			return
		}
		if g.SelectedTower >= 0 {
			if a.hit(1370, 773, 190, 44) {
				g.UpgradeSelected()
				return
			}
			if a.hit(1370, 828, 190, 42) {
				g.SellSelected()
				return
			}
		}
		// Roster selection and drag-to-deploy.
		if ly >= 760 && ly <= 890 && lx >= 20 && lx < 1100 {
			idx := int((lx - 25) / 178)
			if idx >= 0 && idx < len(CatDefs) {
				g.SelectedType = idx
				g.SelectedTower = -1
				g.Dragging = true
				a.DragStartX = lx
				a.DragStartY = ly
				a.Moved = false
				g.DragX = lx
				g.DragY = ly
				return
			}
		}
		// Select an existing defender by clicking its base.
		for i := range g.Towers {
			t := &g.Towers[i]
			if math.Abs(lx-t.X) < 70 && math.Abs(ly-t.Y) < 72 {
				g.SelectedTower = t.ID
				g.SelectedType = -1
				return
			}
		}
		if g.SelectedType >= 0 {
			if lane, col, ok := a.boardCellAt(lx, ly); ok && g.PlaceTower(g.SelectedType, lane, col) {
				a.playClick()
			}
			return
		}
		if g.SelectedType < 0 {
			g.SelectedTower = -1
		}
	case ModeResult:
		if a.hit(1290, 150, 190, 52) {
			a.quitGame()
			return
		}
		if g.ResultStars > 0 && a.hit(580, 555, 440, 64) {
			if g.Mission < MissionCount-1 {
				g.StartMission(g.Mission+1, false)
			} else {
				g.Mode = ModeCampaign
			}
			return
		}
		if g.ResultStars == 0 && a.hit(580, 470, 440, 64) {
			g.StartMission(g.Mission, false)
			return
		}
		if a.hit(600, 650, 400, 55) {
			g.Mode = ModeCampaign
			return
		}
	case ModeSettings:
		if a.hit(1290, 160, 190, 52) {
			a.quitGame()
			return
		}
		if a.hit(850, 326, 280, 56) {
			g.SoundEnabled = !g.SoundEnabled
			g.Save.Sound = g.SoundEnabled
			g.SaveSave()
			a.playClick()
			return
		}
		if a.hit(850, 426, 280, 56) {
			g.MusicEnabled = !g.MusicEnabled
			g.Save.Music = g.MusicEnabled
			g.SaveSave()
			if g.MusicEnabled {
				a.playMusic()
			} else {
				a.stopMusic()
			}
			return
		}
		if a.hit(850, 526, 280, 56) {
			a.toggleFullscreen()
			return
		}
		if a.hit(580, 635, 440, 58) {
			g.Mode = g.SettingsReturn
			return
		}
	case ModeCodex:
		if a.hit(1280, 88, 190, 52) {
			a.quitGame()
			return
		}
		if a.hit(130, 770, 180, 48) {
			g.Mode = g.SettingsReturn
			return
		}
	}
}

func (a *App) quitGame() {
	if a == nil || a.Game == nil {
		return
	}
	a.Game.Save.Sound = a.Game.SoundEnabled
	a.Game.Save.Music = a.Game.MusicEnabled
	a.Game.SaveSave()
	pPostMessage.Call(a.Wnd, WM_CLOSE, 0, 0)
}

func (a *App) mouseMove(x, y float64) {
	lx, ly := a.logicalPoint(x, y)
	a.CursorX, a.CursorY = lx, ly
	if a.Game.Dragging {
		a.Game.DragX = lx
		a.Game.DragY = ly
		if math.Abs(lx-a.DragStartX)+math.Abs(ly-a.DragStartY) > 9 {
			a.Moved = true
		}
	}
}
func (a *App) mouseUp(x, y float64) {
	lx, ly := a.logicalPoint(x, y)
	a.CursorX, a.CursorY = lx, ly
	g := a.Game
	if g.Mode == ModeGame && g.Dragging {
		if lane, col, ok := a.boardCellAt(lx, ly); a.Moved && ok && g.SelectedType >= 0 && g.PlaceTower(g.SelectedType, lane, col) {
			a.playClick()
			if g.Tutorial {
				g.TutorialStep = 1
			}
		}
		g.Dragging = false
	}
}

func (a *App) boardCellAt(x, y float64) (int, int, bool) {
	lane, col := a.cellFromPoint(x, y)
	if lane < 0 || lane >= LaneCount || col < 0 || col >= len(TowerX) {
		return 0, 0, false
	}
	inside := math.Abs(x-TowerX[col]) <= 66 && math.Abs(y-LaneY[lane]) <= 43
	return lane, col, inside
}

func (a *App) cellFromPoint(x, y float64) (int, int) {
	lane := 0
	best := math.Abs(y - LaneY[0])
	for i := 1; i < LaneCount; i++ {
		d := math.Abs(y - LaneY[i])
		if d < best {
			best = d
			lane = i
		}
	}
	col := 0
	best = math.Abs(x - TowerX[0])
	for i := 1; i < len(TowerX); i++ {
		d := math.Abs(x - TowerX[i])
		if d < best {
			best = d
			col = i
		}
	}
	return lane, col
}
func (a *App) playClick() {
	if a.Game.SoundEnabled && len(a.SoundData) > 0 {
		pPlaySound.Call(uintptr(unsafe.Pointer(&a.SoundData[0])), 0, SND_ASYNC|SND_MEMORY|SND_NODEFAULT)
	}
}
func (a *App) playMusic() {
	if a.Game.MusicEnabled && len(a.MusicData) > 0 {
		pPlaySound.Call(uintptr(unsafe.Pointer(&a.MusicData[0])), 0, SND_ASYNC|SND_MEMORY|SND_LOOP|SND_NODEFAULT)
	}
}
func (a *App) stopMusic() { pPlaySound.Call(0, 0, 0) }
func (a *App) toggleFullscreen() {
	if a.Wnd == 0 {
		return
	}
	if !a.Fullscreen {
		var r RECT
		pGetWindowRect.Call(a.Wnd, uintptr(unsafe.Pointer(&r)))
		a.WindowRect = r
		pSetWindowLong.Call(a.Wnd, ^uintptr(15), 0x80000000|0x10000000)
		w, _, _ := pGetSystemMetrics.Call(0)
		h, _, _ := pGetSystemMetrics.Call(1)
		pSetWindowPos.Call(a.Wnd, 0, 0, 0, w, h, 0x0040|0x0020)
		a.Fullscreen = true
	} else {
		pSetWindowLong.Call(a.Wnd, ^uintptr(15), WS_OVERLAPPEDWINDOW|WS_VISIBLE)
		w := int(a.WindowRect.Right - a.WindowRect.Left)
		h := int(a.WindowRect.Bottom - a.WindowRect.Top)
		if w < 640 || h < 480 {
			client := RECT{Left: 0, Top: 0, Right: ScreenW, Bottom: ScreenH}
			pAdjustWindowRectEx.Call(uintptr(unsafe.Pointer(&client)), WS_OVERLAPPEDWINDOW, 0, 0)
			w, h = int(client.Right-client.Left), int(client.Bottom-client.Top)
		}
		pSetWindowPos.Call(a.Wnd, 0, uintptr(int32(a.WindowRect.Left)), uintptr(int32(a.WindowRect.Top)), uintptr(w), uintptr(h), 0x0040|0x0020)
		a.Fullscreen = false
	}
}

func resetStartupLog() {
	dir, err := os.UserConfigDir()
	if err != nil || dir == "" {
		dir = os.TempDir()
	}
	dir = filepath.Join(dir, "KoshkiKroshki")
	if os.MkdirAll(dir, 0755) != nil {
		dir = os.TempDir()
	}
	_ = os.WriteFile(filepath.Join(dir, "startup.log"), nil, 0644)
}

func writeStartupLog(format string, args ...any) {
	dir, err := os.UserConfigDir()
	if err != nil || dir == "" {
		dir = os.TempDir()
	}
	dir = filepath.Join(dir, "KoshkiKroshki")
	if os.MkdirAll(dir, 0755) != nil {
		dir = os.TempDir()
	}
	f, err := os.OpenFile(filepath.Join(dir, "startup.log"), os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0644)
	if err != nil {
		return
	}
	defer f.Close()
	line := time.Now().Format(time.RFC3339) + " " + fmt.Sprintf(format, args...)
	f.WriteString(line + "\r\n")
	if os.Getenv("KOSHKI_DEBUG") == "1" {
		fmt.Println(line)
	}
}

func getLastError() uintptr {
	r, _, _ := pGetLastError.Call()
	return r
}

func showStartupError(message string) {
	msg, _ := syscall.UTF16PtrFromString(message)
	title, _ := syscall.UTF16PtrFromString("Кошки-Крошки — ошибка запуска")
	pMessageBox.Call(0, uintptr(unsafe.Pointer(msg)), uintptr(unsafe.Pointer(title)), 0x10|0x1000)
}

// Keep package imports stable on Windows builds while making paths relative to the executable for diagnostics.
func appDataPath() string          { exe, _ := os.Executable(); return filepath.Dir(exe) }
func utf8Text(s string) string     { return strings.TrimSpace(s) }
func int32ToFloat(v int32) float64 { return float64(v) }

var _ = binary.LittleEndian
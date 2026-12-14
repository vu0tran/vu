// The same operations with govips: go run . MODE DIR
package main

import (
	"fmt"
	"os"

	"github.com/davidbyttow/govips/v2/vips"
)

func must(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func save(img *vips.ImageRef, path string, webp bool) {
	var b []byte
	var err error
	if webp {
		p := vips.NewWebpExportParams()
		p.Quality = 80
		b, _, err = img.ExportWebp(p)
	} else {
		p := vips.NewJpegExportParams()
		p.Quality = 80
		b, _, err = img.ExportJpeg(p)
	}
	must(err)
	must(os.WriteFile(path, b, 0o644))
}

func main() {
	mode, dir := "thumb", "data"
	if len(os.Args) > 1 {
		mode = os.Args[1]
	}
	if len(os.Args) > 2 {
		dir = os.Args[2]
	}
	vips.LoggingSettings(nil, vips.LogLevelError)
	// govips limits libvips to 1 thread unless told otherwise (defaultConcurrencyLevel = 1);
	// GOVIPS_THREADS=0 gives libvips its own default (all cores), as vuvips and the C side use
	if os.Getenv("GOVIPS_THREADS") == "0" {
		vips.Startup(&vips.Config{ConcurrencyLevel: 0})
	} else {
		vips.Startup(nil)
	}
	defer vips.Shutdown()
	switch mode {
	case "thumb":
		img, err := vips.NewThumbnailFromFile(dir+"/big.jpg", 300, 300, vips.InterestingNone)
		must(err)
		save(img, dir+"/out_thumb_go.jpg", false)
		img.Close()
	case "resize":
		img, err := vips.NewImageFromFile(dir + "/big.jpg")
		must(err)
		must(img.Resize(0.25, vips.KernelLanczos3))
		save(img, dir+"/out_resize_go.jpg", false)
		save(img, dir+"/out_resize_go.webp", true)
		img.Close()
	default:
		for i := 0; i < 200; i++ {
			img, err := vips.NewImageFromFile(fmt.Sprintf("%s/img%d.jpg", dir, i))
			must(err)
			must(img.AutoRotate())
			must(img.Resize(0.5, vips.KernelLanczos3))
			must(img.Sharpen(0.5, 2.0, 3.0))
			save(img, fmt.Sprintf("%s/out/go%d.jpg", dir, i), false)
			img.Close()
		}
	}
}

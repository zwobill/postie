# Postie 44B.15 build sources

Open **Start here.html** in the parent folder to assemble the device. The source files are for design changes. Run these commands in a copy of the kit directory because the generators replace the corresponding output files.

## Solid models and fit tests

Use Python with CadQuery 2.8.0, NumPy 2.4.6, trimesh 5.2.5, manifold3d 4.0.0, Shapely 2.2.0, NetworkX 3.6.1 and lxml 6.2.1.

```sh
python Source/make.py
python Source/layout.py
python Source/preview.py
python Source/check.py > Checks/Fit.txt
```

The shared design coordinates are in millimeters, with +Y to the rear and +Z upward. The matrix in Checks/print_parts.json takes installed coordinates to print coordinates. The STL files are already oriented on Z = 0. The GLB files use meters and Y up. The STEP files share one origin. The electronic and cable shapes are simplified references. See Checks/Fit.txt for exclusions.

## Print plates

The included projects were generated with macOS Bambu Studio 02.09.02.65. To rebuild, point the link below to the folder containing BambuStudio.app. This example assumes the application is in Applications. The scratch directory keeps Studio settings and logs separate. The slicer creates editable projects and reopens them for validation. Review the slicer log and the Studio preview before printing.

```sh
export T="$(mktemp -d)"
ln -s /Applications "$T/Studio"
cp Source/bscli "$T/bscli"
chmod +x "$T/bscli"
python Source/profiles.py
python Source/slice.py
```

## Presentation

Use bpy 4.5 in a separate Python environment for `SCALE=97 python Source/render.py`. For the close-up of the underside audio connection, run `python Source/audio_view.py` in the same Blender environment after rendering. The included Blender file has its font packed. The renderer falls back to Blender lettering if the optional family font is unavailable. Install three 0.179.1 and esbuild for `node Source/inspect.cjs`. The optional `node Source/ui_check.cjs` depends on playwright-core and Google Chrome for macOS.

Run `python Source/guide.py` after updating the plate register, artwork and shopping data. The two Excel workbooks in BOM are editable separately. The guide reads the base supplier list. Keep its prices and quantities synchronized with Checks/Shopping.json when changing the shopping defaults. Refresh descriptive text, dimensions, estimates and annotations in the assembly guide whenever the design changes.

## Encoder drive

Part 21 is a separate fixture on plate 10. All robot plates 00 through 09 are the same as 44B.14. Use the motor manufacturer's pin numbering in Wiring.html. The wire paths in Blender and the viewer illustrate the routes and are unsuitable for identifying plug orientation or cutting wires to length. Both wheel drives share the 5 V rail. Check current and repeat the physical tests described in the guide.

Run `python Source/wiring.py` to rebuild the wiring page, then `python Source/wiring_check.py > Checks/Wiring.txt` to cross-check the guide, worksheet rows, endpoints and plug clearance and `python Controls/test_drive.py -v` to run the simulated drive tests. The simulations have no Pi dependency. Set the T environment variable to a scratch directory for the screenshots produced by `node Source/ui_check.cjs` and `node Source/guide_check.cjs`. Keep the wheel signs and raw counts per turn measured on the assembled robot. The 100 to 1 gear ratio in the driver constructor has no effect on raw counts.

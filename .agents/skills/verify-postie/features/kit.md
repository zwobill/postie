# Check the stationary kit and drive preview

Inspect the frozen 44B.15 design, switch projection cards and preview a motor command without applying power.

## Sub-features

- `kit-assets` checks the published files and assembly guides.
- `kit-cards` previews four images and a blank frame.
- `kit-drive` checks the dry run and simulated stops.

## How to get to it (user POV)

Open [the kit guide](../../../../Hardware/Start%20here.html), [the assembly viewer](../../../../Hardware/View%20assembly.html), [wiring](../../../../Hardware/Wiring.html) or [the projection preview](../../../../Hardware/Controls/Project.html) locally. Use the terminal for file and drive checks. The separate projector card files are in [Hardware/Controls/SD](../../../../Hardware/Controls/SD/).

## Driving it with the release kit

**Preconditions**

Run these commands from the repository root. For a standalone download, use the [kit instructions](../../../../Hardware/README.md) inside the extracted folder. Use a local browser with JavaScript. Leave the motor board disconnected.

- **Verify the snapshot.** Run `"$v/scripts/record" kit-files bash -c 'cd Hardware && shasum -a 256 -c Checks/SHA256SUMS'`. Require exit zero and no failed files. Inspect the assembly and wiring links. Select Rear, then Hardware layout. Move the Shell slider to inspect the internal layout.
- **Preview cards.** Open `Hardware/Controls/Project.html`. Use the buttons and keys 1 through 4 to show Focus, Birthday, Reminder and Welcome. Choose Full screen, press Esc, then press B or Blank. Expect a black canvas. Capture the card and blank states separately.
- **Preview a command.** Run `"$v/scripts/record" drive-dry python3 Hardware/Controls/drive.py test-a`. Expect `Dry run. test-a No hardware accessed.` Run `"$v/scripts/record" drive-tests python3 Hardware/Controls/test_drive.py -v` and require `OK`. Confirm `test_no_hardware` passes. It fails if the dry run reaches the power check.

## Gotchas

These checks prove file integrity and software behavior only. The browser does not send images to a projector. The separate [bench procedure](../../../../Hardware/README.md#build-the-prototype) needs physical hardware and supervision. Neither powered drive mode belongs in this verification run.

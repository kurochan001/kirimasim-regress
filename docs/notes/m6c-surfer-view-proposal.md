# M6c proposal for opening saved waveforms in Surfer

[日本語](m6c-surfer-view-proposal.ja.md)

The triage plan opens a saved attempt in Surfer. Its file can come from a supported simulator or a runner script. Surfer remains an optional program. The client is based on the published WCP specification and is tested against the viewer binary. [Protocol specification](https://gitlab.com/waveform-control-protocol/wcp/-/raw/main/README.md) · [Surfer commands](https://docs.surfer-project.org/book/commands/)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `9236b33`.

## Choices

- Have the tool launch and manage a viewer and a remote waveform server. This would add viewer lifecycle and remote storage behavior.
- Connect to an explicitly enabled local WCP listener in Surfer. Choose the attempt and waveform from the saved regression. This is the recommendation.

## Recommended interface

- `view <directory> <test>/<seed>[/attempt-<n>]` opens the saved waveform. Use `unseeded` for a test without a seed. If the attempt is omitted, prefer the primary attempt with a waveform, then the first saved diagnostic attempt with a waveform. If one attempt has several waveforms, identify it with `--waveform <relative path>`. Resolve waveforms and other attempt evidence inside the regression. Support Surfer's local VCD, FST and GHW files.
- Connect to the WCP listener on loopback, port 54321 by default. `--port` identifies a local listener on another port. Exchange greetings, wait for the viewer's waveform-ready event and check each response. Test Surfer 0.7.0 with its verified packaged binary, extracted into a temporary directory for acceptance.
- `--signal` selects hierarchical signals. The plan's optional `wave_signals` field supplies the default list. In Excel and CSV this is the Wave signals column. If the list is absent, a saved first-error scope can supply the displayed scope. Move the cursor, add a marker and center the viewport when the error time and waveform time scale can be established. An explicit `--time-fs` can supply the time. Use kirimasim's saved P10 result for its error time and scope. For an Icarus VCD, use the recorded log time and confirmed waveform timescale.
- When a waveform is recorded, the Excel Waveform column gives the command with its test, seed and attempt. The saved result stays available. Report an unavailable viewer, absent or ambiguous artifact, or an unsupported positioning operation with the detail the person needs.

## Acceptance

- Use a small fake WCP server to check framing, handshake, file loading, asynchronous events and the order of the viewport commands.
- Open a real VCD in Surfer, add two signals, and center and mark it at the first differing time from M6b. Check a saved failure with no time and a report command for a diagnostic waveform.

## Not confirmed

- Remote Surver sessions and positioning in formats whose native timestamp precision is unavailable. The first client uses a viewer with local access to the saved waveform.

## Acceptance record

Surfer 0.7.0 accepted the version 0 greeting, the load request, and the waveform-ready subscription. It opened an actual Icarus Verilog diagnostic VCD. Two signals and one marker appeared in the viewer's WCP item list, and cursor and viewport requests at 5 ns were acknowledged. Reopening the same file with an explicit time also worked. The Excel report linked to the diagnostic attempt.

On this release the greeting advertises `cursor_set`, while the accepted request is `set_cursor`. The marker command uses a `markers` list and a `time` field. The client accounts for these differences from the published schema at `3b095f7`. The kirimasim time fixture uses the documented P10 steps and precision from `d9d7715`. [WCP schema](https://gitlab.com/waveform-control-protocol/wcp/-/blob/3b095f79879bb09cf4ce6b561e5fc36d2a99853d/wcp-schema.json) · [kirimasim result fields](https://github.com/kurochan001/kirimasim/blob/d9d771544d5579a976824dc7eb6d4f119ba50a24/docs/spec/CLI.md)

# Local YOLO Model Setup

The application requires a compatible YOLO model file available on the local
machine. Do not download model weights at runtime, commit large weights, or
fabricate placeholder weights.

1. Obtain a model from an approved local source and verify its license.
2. Place the model in this directory or provide its runtime path through the
   temporary settings control.
3. Confirm that the model supports person detection and that class `0` maps to
   `person` for the selected model format.

The application must report a clear model initialization error when the file is
missing or invalid and continue to avoid external inference services.


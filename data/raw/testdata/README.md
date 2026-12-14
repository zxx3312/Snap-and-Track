# data/raw/testdata: original receipt photos

- 103 original HEIC photos taken with an iPhone; the file names are the original names on the phone (IMG_0567.HEIC … IMG_0673.HEIC).
- No image processing at all: no cropping, rotation, compression or re-encoding. The only change was removing the GPS location, as required by the privacy section of the proposal; the pixel data and all other metadata such as capture time, device model and orientation are unchanged (the hash of the decoded pixels was checked for every photo).
- The orientation is stored in EXIF Orientation (mostly 6, meaning the image must be rotated 90° clockwise for display); apply the EXIF rotation when reading.
- The same receipt may have been photographed more than once (for example IMG_0567, IMG_0568, IMG_0569); keep these in the same split when dividing training/validation/test sets.
- The photos show information printed on the receipts, such as the last four digits of card numbers and cashier names.
- `/data/*` is in .gitignore; these files were force-added.
- The crops used in the project are in `data/images/photo_IMG_*.jpg`; this directory keeps only the original HEIC files, and the uncropped JPGs from the conversion were removed. See `data/metadata/crop_manifest.json` for source hashes and crop coordinates.

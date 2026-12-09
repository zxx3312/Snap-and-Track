# data/raw/testdata：原始小票照片

- 103 张 iPhone 拍摄的原始 HEIC 照片，文件名为手机里的原始文件名（IMG_0567.HEIC … IMG_0673.HEIC）。
- 没有做任何图像处理：没有裁剪、旋转、压缩或重新编码。唯一的改动是按 proposal 的隐私要求删除了 GPS 定位信息；像素数据和拍摄时间、机型、方向等其余元数据都保持原样（已逐张核对解码后的像素哈希）。
- 方向记录在 EXIF Orientation 里（大多是 6，即显示时需要顺时针转 90°），读取时请按 EXIF 转正。
- 同一张小票可能拍了不止一张（例如 IMG_0567、IMG_0568、IMG_0569），划分训练/验证/测试集时要放在同一个划分里。
- 照片上能看到卡号后四位、收银员名字等票面信息。
- `/data/*` 在 .gitignore 里，这些文件是强制添加的。
- 正式使用的裁剪图已整理到 `data/images/photo_IMG_*.jpg`；本目录只保留原始 HEIC，转换过程中的未裁剪 JPG 已清理。来源哈希与裁剪坐标见 `data/metadata/crop_manifest.json`。

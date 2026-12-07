# 本地数据

`raw/` 用于保存原始小票照片、扫描件和 PDF，后续标注可放在 `annotations/`。
除本说明外，本目录内容不进入 Git。Colab 训练数据在云端下载，不需要提前放到这里。

现有自采 PDF 位于 `data/testset.pdf`。OCR 入口为
`notebooks/03_paddleocr_layoutlmv3_colab.ipynb` 或 `scripts/run_receipt_ocr.py`；
预测结果保存到仓库的 `runs/`，与原始文件分开，不能直接作为人工正确答案。
当前文件被忽略；旧版本中的文件是否仍在 Git 历史中是另一回事，本次未修改提交历史。

自采数据按原始小票划分训练、开发和最终测试集，同一张小票的不同照片保持在同一划分中。

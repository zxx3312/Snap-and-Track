# Snap-and-Track

第一阶段：LayoutLMv3 小票字段识别。后续商品分类计划使用 DistilBERT。

将 [`notebooks/01_train_layoutlmv3_colab.ipynb`](notebooks/01_train_layoutlmv3_colab.ipynb)
上传到 Google Colab，选择 **T4 GPU**，从上到下运行。Notebook 自包含，
不需要上传 `src/` 或本地数据；WildReceipt、CORD 和预训练权重都在 Colab 下载。
默认完整训练，最后提供包含最佳模型、processor、标签映射、验证报告和推理代码的 ZIP。

- 可设置 `USE_GOOGLE_DRIVE=True` 持久保存 checkpoint；续训设置 `RESUME_FROM_CHECKPOINT=True`。
- `SMOKE_TEST=True` 是 10 步调试运行，不能作为正式训练结果。
- 本阶段使用公开数据的人工文字/框，验证指标是词级字段 F1，不是实际 OCR 端到端 item F1。
- 未标注字段设为 `-100`；WildReceipt 模糊商品价格保持 `ITEM_PRICE_UNSPECIFIED`。
- 支持长小票窗口与全局词 ID 合并；消费分类的 12 类不是这个模型的字段标签。
- 本 notebook 不读取本地 `testset.pdf`，也不把公开 benchmark test split 当最终测试集。
- 下一阶段需要接真实 OCR、自采开发集适配、商品金额配对及独立自采测试。

开发文件：`src/receipt_layoutlmv3.py` 是 notebook 内嵌模块的源文件；修改后运行
`python scripts/build_layoutlmv3_notebook.py` 重建 notebook。
`python -m pytest tests/test_layoutlmv3_pipeline.py -q` 运行本地离线检查，
使用合成数据、现场创建的小词表和随机初始化的极小模型，不下载数据或权重。

数据与模型来源、限制及运行说明均写在 notebook 中。实测训练成绩由 Colab 运行产生，仓库不附带虚构结果。

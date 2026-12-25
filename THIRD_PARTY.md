# 第三方组件与模型

本副本不包含 ONNX 权重。人脸筛查脚本使用下列文件：

- `assets/face/face_detection_yunet_2023mar.onnx`：OpenCV Zoo [YuNet 模型目录](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)，该目录标注 MIT。
- `assets/face/face_recognition_sface_2021dec.onnx`：OpenCV Zoo [SFace 模型目录](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface)，该目录包含 Apache 2.0 许可证。


官方 OpenCV Zoo 对应文件的 Git LFS 指针给出的大小和 SHA-256：

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| `face_detection_yunet_2023mar.onnx` | 232,589 | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` |
| `face_recognition_sface_2021dec.onnx` | 38,696,353 | `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79` |

校验时比较实际下载文件的 SHA-256 和字节数，避免误保存 Git LFS 指针文本。上游更新模型时应重新核对。
上游模型目录的许可证文件副本保留在 `assets/face/`。具体权重的来源、训练数据、再分发与商业使用条件应结合上游资料核实；SFace 存在[上游授权问题讨论](https://github.com/opencv/opencv_zoo/issues/313)，不能仅据目录许可证断言所有使用场景均已获授权。用户决定使用时，自行从可信上游取得匹配文件，确认授权和完整性后放入上述路径。没有模型时不运行 `faces.py`，使用人工对照。

`assets/h3-fl2va.json` 是 ComfyUI 工作流示例，不含 MiniMax 模型。ComfyUI、节点、MiniMax 模型及 Python 第三方依赖需分别获取，并遵循各自条款。

# ONNX Models Store (Tầng 1 - AI Tự Chủ 0đ)

Các file đã trích xuất từ `NVTthai2802/Do-an-co-so`:
- `best.onnx` — Nhận diện số viết tay / thẻ số (0–10)
- `quickdraw.onnx` + `quickdraw.onnx.data` + `quickdraw_classes.txt` — Nhận diện hình vẽ trên không (`AirDraw`)

Các file tùy chọn có thể bổ sung vào thư mục này để kích hoạt thêm mô hình cục bộ:
- `letter.onnx` + `letter_classes.txt` (mẫu `0: A`, `1: B`, ...) — Nhận diện chữ cái viết tay/vẽ trên không
- `yolo11n.onnx` + `coco_classes_vi.txt` (đã có sẵn) — Nhận diện 80 đồ vật quen thuộc quanh nhà bằng ONNX Runtime CPU

Cấu hình luồng CPU cho Laptop i3 / VPS 4 vCPU qua biến môi trường:
- `ORT_INTRA_OP_NUM_THREADS=2`
- `KIDLEARN_RECOGNITION_CONFIDENCE=0.25`

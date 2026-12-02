# Cài đặt và chạy

Xem [README gốc](../README.md) để clone, tạo môi trường, cài thư viện và cấu hình ESP32.

Nếu đang ở thư mục chứa README này, chạy ở ba terminal có cùng môi trường Python:

```sh
python isac_node/main.py --mode simulation
```

```sh
python -m uvicorn edge_server.app:app --host 127.0.0.1 --port 8000
```

```sh
npm --prefix dashboard ci
npm --prefix dashboard run dev
```

Mở [dashboard](http://localhost:5173).

Sau khi cập nhật, cài lại thư viện backend rồi khởi động lại các terminal:

```sh
python -m pip install -r edge_server/requirements.txt
python -B -m unittest discover -s tests -v
```

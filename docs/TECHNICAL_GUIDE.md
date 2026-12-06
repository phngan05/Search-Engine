# Tài liệu kỹ thuật — Paper Atlas

## 1. Phạm vi

Paper Atlas là giao diện web tìm kiếm bài báo arXiv. Tài liệu này mô tả phần Next.js do Phát phụ trách và cách giao diện trao đổi với backend. Hệ thống đầy đủ còn có pipeline Python, Elasticsearch/Lucene, FastAPI và Kibana; cấu hình chạy chung nằm ở `docker-compose.yml` và hướng dẫn cài đặt ở `README.md`.

## 2. Kiến trúc giao diện

```text
Trình duyệt
  └── Next.js (cổng 3000)
       ├── /                 trang khám phá, bộ lọc, kết quả và thư viện đã lưu
       ├── /papers/{id}      trang chi tiết bài báo
       ├── /guide            hướng dẫn sử dụng
       └── /api/{path}       proxy cùng origin tới FastAPI (cổng 8000)
                                └── Elasticsearch (cổng 9200)
```

Proxy tránh việc client gọi backend khác origin trực tiếp. URL truy vấn lưu từ khóa và bộ lọc trong query string để có thể tải lại hoặc chia sẻ một phiên tìm kiếm. Khi backend đang ở chế độ minh họa, giao diện hiển thị nhãn dữ liệu minh họa; chế độ này dùng fixture cục bộ, không phải kết quả từ corpus arXiv.

## 3. Chức năng giao diện

- **Tìm kiếm:** thanh tìm kiếm có gợi ý tiêu đề; hỗ trợ bàn phím mũi tên và Enter.
- **Kết quả:** thẻ bài báo hiển thị tiêu đề, tác giả, ngày, danh mục, tóm tắt và highlight do API trả về.
- **Bộ lọc:** một hoặc nhiều mã danh mục, khoảng ngày, độ dài tóm tắt và tùy chọn fuzzy. Có thể sắp xếp theo độ liên quan hoặc ngày; kết quả phân trang theo URL.
- **Danh mục:** mặc định chỉ hiện 10 mục để sidebar gọn; nhập mã/tên để lọc, hoặc mở danh sách đầy đủ. Bộ lọc vẫn giữ các lựa chọn đã chọn trong URL.
- **Chi tiết:** trang bài báo có liên kết arXiv và thao tác sao chép trích dẫn.
- **Thư viện:** lưu bài trên trình duyệt hiện tại bằng `localStorage`; dữ liệu không đồng bộ giữa thiết bị.
- **Trạng thái:** có giao diện đang tải, lỗi có thể thử lại, kết quả rỗng, thông báo chế độ demo và hỗ trợ giảm chuyển động.

## 4. API được giao diện sử dụng

| Phương thức/đường dẫn | Vai trò |
|---|---|
| `GET /search` | Tìm kiếm, phân trang, sắp xếp, fuzzy và lọc |
| `GET /suggestions?q=...` | Gợi ý tiêu đề trong lúc nhập |
| `GET /categories` | Danh mục, tên hiển thị và số lượng |
| `GET /papers/{id}` | Chi tiết theo ID arXiv |

Frontend gọi các đường dẫn này qua route proxy Next.js. Schema phản hồi dùng tại `frontend/lib/types.ts`; hàm gọi API tập trung ở `frontend/lib/api.ts`. Tài liệu OpenAPI tương tác của backend có tại `http://127.0.0.1:8000/docs`.

## 5. Chạy và phát triển frontend

Yêu cầu Node.js 20.9 trở lên theo README dự án.

```powershell
cd Search-Engine/frontend
npm install
npm run dev
```

Mở `http://127.0.0.1:3000`. Để có tìm kiếm Elasticsearch, trước đó cần khởi động hạ tầng và backend theo README tại thư mục `Search-Engine`. `npm run build` tạo bản production; `npm run lint` chạy ESLint.

Các khu vực mã nguồn chính:

- `app/page.tsx`, `components/SearchWorkspace.tsx`: điều phối tìm kiếm và trạng thái giao diện.
- `components/SearchBar.tsx`, `PaperCard.tsx`, `PaperDetail.tsx`: thành phần tìm kiếm và bài báo.
- `app/papers/[...id]/page.tsx`, `app/guide/page.tsx`: trang chi tiết và hướng dẫn.
- `app/api/[...path]/route.ts`: chuyển tiếp request tới backend.
- `app/globals.css`: thiết kế responsive và trạng thái tương tác.

## 6. Giới hạn đã biết

- Thư viện lưu trong `localStorage` thuộc một trình duyệt và thiết bị.
- Gợi ý phụ thuộc endpoint backend và dữ liệu đã được lập chỉ mục.
- Chế độ demo dùng tập fixture nhỏ để minh họa chức năng, không đại diện độ phủ corpus.
- Benchmark truy hồi hiện có trong repo sử dụng pseudo-label lấy từ kết quả baseline; các metric đó không phải đánh giá relevance độc lập của người dùng/chuyên gia. Xem `docs/drafts/content/evaluation.tex` và artifact trong `evaluation/` trước khi trích số liệu.
- Cấu hình Compose dành cho phát triển cục bộ; xem README trước khi mở các cổng dịch vụ ra mạng.

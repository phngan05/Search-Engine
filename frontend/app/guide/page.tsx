import Link from "next/link";
import Brand from "@/components/Brand";

export default function Guide() {
  return <>
  <div className="document-shell">
    <header>
      <Brand/>
        <Link href="/" className="text-link">Về thư viện →</Link>
        </header>
        <main className="guide-main">
          <div className="eyebrow">
            MỘT ĐIỂM BẮT ĐẦU CHO SỰ TÒ MÒ
          </div>
          <h1>Khám phá cùng Paper Atlas.</h1>
          <p className="guide-intro">
            Một không gian gọn gàng để tìm kiếm bài báo khoa học, theo dấu ý tưởng và xây dựng thư viện nghiên cứu của riêng bạn.
          </p>
          <section>
            <h2>01. Đặt một câu hỏi bằng từ khóa</h2>
            <p>
              Tìm theo chủ đề, tiêu đề hoặc tên tác giả. Dùng một vài từ tiếng Anh cụ thể, ví dụ 
              <Link href="/?q=neural+retrieval">neural retrieval</Link>. Gợi ý xuất hiện khi nhập từ hai ký tự; dùng phím mũi tên và Enter để chọn.
            </p>
          </section>
          <section>
            <h2>02. Thu hẹp để nhìn rõ hơn</h2>
            <p>
              Lọc theo lĩnh vực, ngày công bố và số từ trong tóm tắt. Chọn nhiều lĩnh vực để tìm bài thuộc bất kỳ lĩnh vực đã chọn. Các nhóm bộ lọc được kết hợp với nhau. Tùy chọn hỗ trợ lỗi gõ bật tìm gần đúng.
            </p>
            <p>
              Kết quả mặc định ưu tiên độ liên quan BM25 với tiêu đề có trọng số cao hơn. Bạn cũng có thể sắp xếp theo ngày. URL lưu truy vấn và bộ lọc để chia sẻ hoặc mở lại.
            </p>
          </section>
          <section>
            <h2>03. Giữ lại những điều đáng đọc</h2>
            <p>Nhấn biểu tượng đánh dấu để lưu bài báo. Mục Bài đã lưu giữ nội dung trên trình duyệt hiện tại; dữ liệu này không đồng bộ giữa các thiết bị. Mở chi tiết để đọc tóm tắt và sao chép trích dẫn văn bản.</p>
          </section>
          <section>
            <h2>Về dữ liệu và giới hạn</h2>
            <p className="flex items-center gap-2">
              <span> Nguồn dữ liệu: </span>
              <a 
              href="https://www.kaggle.com/datasets/sumitm004/arxiv-scientific-research-papers-dataset"
              target="_blank"
              rel="noopener noreferrer"
              > 
               arXiv Scientific Research Papers Dataset.
              </a>
            </p>
            <p>Bộ dữ liệu này không bao gồm toàn bộ các bài báo khoa học trên nền tảng arXiv. Bộ dữ liệu này chỉ là một tuyển tập các bài báo nghiên cứu được chọn lọc từ arXiv, bao gồm nhiều lĩnh vực khoa học khác nhau như Trí tuệ nhân tạo, Học máy, khoa học máy tính, toán học và nhiều lĩnh vực khác.</p>
          </section>
          <Link href="/" className="primary-button">Bắt đầu khám phá →</Link>
        </main>
      </div>;
  </>
}

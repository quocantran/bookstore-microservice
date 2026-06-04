# Bảng Mô Tả Use Case — Hệ Thống Bán Hàng Trực Tuyến

> **Ghi chú:** Diagram hiện tại đã gần đầy đủ, cần **bổ sung 3 UC**: Xem chi tiết sản phẩm, Quản lý danh mục, Quản lý địa chỉ giao hàng.

## Actor

| Actor | Mô tả |
|-------|-------|
| Người dùng | Actor tổng quát, bao gồm cả Khách hàng và Quản trị viên (generalization) |
| Khách hàng | Người mua hàng, có tài khoản customer, thực hiện mua sắm và tương tác AI |
| Quản trị viên | Nhân viên quản lý hệ thống (staff), quản lý sản phẩm, đơn hàng, vận chuyển |

## Use Case

| UC | Tên | Actor | Mô tả | Service |
|----|------|-------|-------|---------|
| UC01 | Đăng ký | Người dùng | Tạo tài khoản mới (customer/staff) để sử dụng hệ thống | customer, staff |
| UC02 | Đăng nhập | Người dùng | Xác thực bằng email/password, nhận JWT token để truy cập hệ thống | customer, staff |
| UC03 | Quản lý tài khoản | Người dùng | Xem, cập nhật thông tin cá nhân (tên, email, số điện thoại) | customer, staff |
| UC04 | Tìm kiếm sản phẩm | Khách hàng | Tìm sản phẩm theo từ khóa, lọc theo danh mục, giá, sắp xếp kết quả | product |
| UC05 | Xem chi tiết sản phẩm | Khách hàng | Xem thông tin đầy đủ: mô tả, giá, tồn kho, đánh giá, sản phẩm tương tự | product, comment-rate |
| UC06 | Nhận gợi ý sản phẩm | Khách hàng | Nhận danh sách sản phẩm cá nhân hóa bằng AI (LSTM + Graph + RAG) dựa trên hành vi | recommender |
| UC07 | Hỏi đáp với Chatbot | Khách hàng | Hỏi chatbot AI về sản phẩm, nhận câu trả lời ngữ nghĩa qua RAG + Gemini | recommender |
| UC08 | Quản lý giỏ hàng | Khách hàng | Thêm, sửa số lượng, xóa sản phẩm trong giỏ hàng | cart |
| UC09 | Đặt hàng | Khách hàng | Tạo đơn hàng từ giỏ hàng, chọn địa chỉ và phương thức vận chuyển | order |
| UC10 | Thanh toán đơn hàng | Khách hàng | Xác nhận thanh toán cho đơn hàng, cập nhật trạng thái qua Saga/CDC | pay |
| UC11 | Xem đơn hàng đã mua | Khách hàng | Xem danh sách và chi tiết đơn hàng, theo dõi trạng thái vận chuyển | order, ship |
| UC12 | Đánh giá sản phẩm | Khách hàng | Viết đánh giá, cho điểm sao (1-5) cho sản phẩm đã mua | comment-rate |
| UC13 | Quản lý địa chỉ | Khách hàng | Thêm, sửa, xóa, đặt mặc định địa chỉ giao hàng | customer |
| UC14 | Quản lý sản phẩm | Quản trị viên | CRUD sản phẩm: thêm, sửa, xóa, cập nhật tồn kho, giá | product, staff |
| UC15 | Quản lý danh mục | Quản trị viên | CRUD danh mục sản phẩm: tạo, sửa, xóa nhóm phân loại | product |
| UC16 | Quản lý đơn hàng | Quản trị viên | Xem tất cả đơn hàng, cập nhật trạng thái (xác nhận, hủy) | order |
| UC17 | Quản lý vận chuyển | Quản trị viên | Quản lý phương thức vận chuyển, cập nhật trạng thái giao hàng | ship |

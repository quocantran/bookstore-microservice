XÂY DỰNG DỊCH VỤ AI
==============
chúng tôi đang xây dựng thương mại điện tử với dịch vụ vi tính DJANGO. Chúng tôi xây dựng dịch vụ AI để hỗ trợ khách hàng dựa trên hành vi của họ (khi dịch vụ, thêm_vào_ giỏ hàng.... VÀ sử dụng trò chuyện với RAG). Cách xây dựng: 1. Kiến thức dựa trên Đồ thị 2. Học sâu về phân tích hành vi 3. RAG/CHAT
Cơ bản bạn đang thiết kế một lớp AI cấp sản xuất trên cùng hệ thống thương mại điện tử vi dịch vụ — đây chính xác là hướng dẫn các nền tảng hiện đại (Amazon, Shopee, TikTok Shop) đang tiến về phía.
Hãy kết cấu điều này một cách sạch sẽ và học thuật, nhưng vẫn thiết thực để thực hiện trong dịch vụ vi mô Django.
Kiến trúc tổng thể
Bạn sẽ có 3 hệ thống phụ AI:
Hành vi của người dùng → (1) Căn cứ kiến thức đồ thị → (2) Học sâu → (3) Trò chuyện RAG
Bố trí dịch vụ vi mô:
dịch vụ người dùng → hồ sơ, auth
sản phẩm-dịch vụ → danh mục
tương tác-dịch vụ → nhật ký (tìm kiếm, nhấp vào, giỏ hàng, mua hàng)
dịch vụ ai → (tâm điểm của bạn)
Cơ sở kiến thức dựa trên đồ thị (CORE)
Tại sao lại là đồ thị?
Thương mại điện tử không phải là bản tính, nó là mối quan hệ:
Sản phẩm của người dùng
Hạng mục sản phẩm
Người dùng (hành vi tương tự)
Truy vấn sản phẩm
→ Đồ thị chụp ngữ cảnh + cấu trúc
Phác đồ đồ thị
Xác định một đồ thị tuyệt vời:
Nodes:
Người dùng UUU
Sản phẩm PPP
Chuyên mục CCC
Query QQQ
Các cạnh:
U→PU\nPU hẹp phải→P: đã xem / nhấp / mua
U→QU \nRightarrow QU→Q: đã tìm kiếm
P→CP \nCP phải CP→C: thuộc_to
PPP \leftrightarrow PPP: điểm tương đồng
Tùy chọn lưu trữ
Lựa chọn A (Tốt nhất cho nghiên cứu + linh hoạt):
Neo4j
Truy vấn với Cypher
Đi du lịch dễ dàng cho RAG
Tùy chọn B (Sản xuất có thể cân):
TigerGraph
Amazon Neptune
Ví dụ Đồ thị Ba
(User123) -[đã xem]-> (iPhone14)
(User123) -[đã tìm kiếm]-> ("điện thoại giá rẻ")
(iPhone14) -[thuộc_về]-> (Smartphone)
Ý tưởng chính (QUAN TRỌNG)
Thay vì lưu trữ nhật ký thô → xây dựng đồ thị semantic
Các hành vi tổng hợp thành các cạnh trọng lượng:
wu,p=α ⋅clicks+ β⋅cart+ γ⋅purchasesw_{u,p} = \alpha \cdot clicks+ \beta \cdot cart+ \gamma \cdot muawu,p =α ⋅clicks+ β⋅cart+ γ⋅purchases
Điều này trở thành đại diện cho niềm tin/lợi ích của bạn
Học hỏi chuyên sâu để phân tích hành vi
Đây là nơi sức mạnh nghiên cứu của bạn (GNN, SPD, người mẫu tin tưởng) xuất hiện.
Lựa chọn A: Mô hình tiếp theo (cơ sở)
Mạng thần kinh định kỳ
Bộ nhớ dài ngắn hạn
Người mẫu:
Chuỗi người dùng:
(tìm kiếm → nhấp vào → giỏ hàng → mua hàng)
→ Dự đoán hành động/sản phẩm tiếp theo
Tùy chọn B: Mạng thần kinh đồ thị (ĐÃ KHUYÊN DÙNG)
Mạng thần kinh đồ thị
Áp dụng trên đồ thị của bạn:
hu=GNN(N(u))h_u = \text{GNN}( \mathcal{N}(u) )hu =GNN(N(u))
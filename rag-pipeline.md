3.6 RAG (Retrieval-Augmented Generation)
3.6.1 Pipeline
Bên cạnh Recommendation Engine, hệ thống còn tích hợp mô hình RAG (Retrieval-Augmented Generation) nhằm hỗ trợ chatbot tìm kiếm ngữ nghĩa và phản hồi theo ngữ cảnh người dùng.
Pipeline xử lý của hệ thống gồm các bước:
User Query
   ↓
Intent Classification
   ↓
Retrieval (FAISS / Product Lookup)
   ↓
Gemini LLM Generation
   ↓
Fallback Response (nếu LLM unavailable)
Quy trình hoạt động:
Người dùng gửi câu hỏi hoặc yêu cầu recommendation.
Hệ thống thực hiện phân loại intent.
Tùy theo intent, hệ thống sẽ:
Truy vấn semantic search bằng FAISS
Fuzzy matching tên sản phẩm
Hoặc trả lời trực tiếp với greeting intent
Kết quả retrieval được đưa vào Gemini LLM để sinh phản hồi tự nhiên.
Nếu Gemini không khả dụng, hệ thống sử dụng response template động để đảm bảo chatbot luôn hoạt động.
Kiến trúc RAG giúp chatbot:
Hiểu ngữ nghĩa câu hỏi
Tìm kiếm sản phẩm liên quan
Tư vấn theo ngữ cảnh
Sinh phản hồi tự nhiên bằng tiếng Việt
3.6.2 Intent Classification
Hệ thống sử dụng phương pháp rule-based để phân loại intent dựa trên keyword matching sau khi chuẩn hóa câu truy vấn tiếng Việt.
Quá trình normalization bao gồm:
Chuyển về lowercase
Loại bỏ dấu tiếng Việt
Loại bỏ ký tự đặc biệt
Các intent được hỗ trợ:
Intent
Ví dụ từ khóa
Chức năng
greeting
xin chào, hello, hi
Trả lời thân thiện
product_detail
thông tin, mô tả, cấu hình
Tra cứu chi tiết sản phẩm
price_query
giá, bao nhiêu
Trả lời giá sản phẩm
recommendation
gợi ý, nên mua gì
Recommendation sản phẩm
compare
so sánh, khác gì
So sánh nhiều sản phẩm
general
fallback
Semantic search thông thường


Mỗi intent sẽ được định tuyến đến pipeline xử lý phù hợp nhằm tối ưu chất lượng phản hồi. 
3.6.3 Vector Database với FAISS
Mô hình embedding sử dụng:
paraphrase-multilingual-MiniLM-L12-v2
Mô hình này hỗ trợ embedding đa ngôn ngữ, bao gồm tiếng Việt, với kích thước vector:
embedding_dim=384
Trong trường hợp không thể load SentenceTransformer, hệ thống fallback sang TF-IDF Vectorizer nhằm đảm bảo chatbot vẫn hoạt động.

Cấu hình FAISS:
Thành phần
Giá trị
Index Type
IndexFlatIP
Similarity
Cosine Similarity
Embedding Data
name + description + category + metadata

Dữ liệu embedding bao gồm:
Tên sản phẩm
Mô tả
Danh mục
Metadata liên quan
Các artifact được lưu gồm:
File
Nội dung
faiss_products.index
Vector index
product_metadata.json
Metadata sản phẩm

3.6.4 Retrieval 
Sau khi xác định intent, hệ thống thực hiện semantic retrieval để tìm các sản phẩm phù hợp với truy vấn người dùng.
Quy trình retrieval gồm các bước:
Encode câu query thành vector embedding.
Tìm kiếm vector tương đồng bằng:
FAISS
Hoặc TF-IDF cosine similarity (fallback)
Lọc và rerank kết quả.
Hàm retrieval chính: search(query, top_k, allow_lazy_load)
Hệ thống áp dụng thêm các bước xử lý:

Kỹ thuật
Mục đích
Minimum score threshold
Loại bỏ kết quả không liên quan
Category detection
Nhận diện category trong query
Price constraint parsing
Nhận diện khoảng giá
Price sorting
Sắp xếp theo giá

 
Ví dụ: "laptop dưới 20 triệu"
Hệ thống sẽ:
Nhận diện category: laptop
Nhận diện ràng buộc giá: < 20 triệu
Ưu tiên các sản phẩm phù hợp điều kiện
Điều này giúp tăng độ chính xác của recommendation theo nhu cầu thực tế của người dùng.
3.6.5 Product Detail Lookup
Khi intent thuộc nhóm:
product_detail
price_query
hệ thống sẽ thực hiện tra cứu chi tiết sản phẩm thay vì semantic recommendation thông thường.
Quy trình xử lý gồm:
Bước 1: Fuzzy Matching tên sản phẩm
Hệ thống sử dụng hàm:
_find_product_by_name(query)
để tìm sản phẩm gần đúng trong metadata.
Các chiến lược matching gồm:
Exact substring matching
Query nằm trong tên sản phẩm
Partial word matching
Việc fuzzy matching giúp chatbot xử lý tốt các trường hợp:
Sai chính tả nhẹ
Thiếu từ khóa
Viết tắt tên sản phẩm
Bước 2: Gọi Product API
Sau khi tìm được sản phẩm phù hợp, hệ thống gọi Product Service:
GET /api/products/{id}/
để lấy thông tin chi tiết.
Thông tin trả về có thể bao gồm:
Giá sản phẩm
Mô tả
Thương hiệu
Thông số kỹ thuật
Tác giả / nhà xuất bản
Chất liệu / màu sắc
tùy theo từng loại sản phẩm.
Bước 3: Sinh phản hồi
Dữ liệu chi tiết sản phẩm sẽ được đưa vào Gemini LLM(Nếu có API KEY) để sinh phản hồi tự nhiên bằng tiếng Việt.
Ví dụ chatbot có thể trả lời:
Giá sản phẩm
Thông số nổi bật
So sánh sản phẩm
Recommendation liên quan
Cách tiếp cận này giúp chatbot kết hợp được:
Semantic search
Structured product data
Natural language generation
từ đó nâng cao trải nghiệm tư vấn sản phẩm cho người dùng.
3.6.6 Personalized Recommendation
Khi intent thuộc nhóm recommendation và request có user_id, hệ thống sẽ thực hiện recommendation theo thời gian thực dựa trên hành vi mới nhất của người dùng.
Quy trình xử lý gồm:
Truy vấn dữ liệu real-time từ:
ViewEvent
PurchaseEvent
UserBehavior
Xây dựng hồ sơ sở thích người dùng (user profile) dựa trên:
Category frequency
Domain frequency
Lịch sử tương tác gần nhất
Thực hiện semantic retrieval bằng FAISS.
Áp dụng profile boost cho các sản phẩm phù hợp với sở thích người dùng.
Giảm điểm (×0.3) đối với các sản phẩm đã mua trước đó nhằm tránh recommendation trùng lặp.
Cơ chế này cho phép hệ thống phản ánh hành vi mới của người dùng ngay lập tức mà không cần retrain lại mô hình Deep Learning.
3.6.7 Generation
Sau bước retrieval, hệ thống sử dụng Large Language Model để sinh phản hồi tự nhiên bằng tiếng Việt.
Quy trình generation gồm các bước:
Lựa chọn system prompt tương ứng với từng intent.
Gửi context và lịch sử hội thoại đến mô hình Gemini.
Sinh phản hồi dựa trên dữ liệu retrieval và ngữ cảnh cuộc hội thoại.
Hệ thống sử dụng: Gemini 2.0 Flash
thông qua google.genai SDK.
Để tối ưu tốc độ và chi phí xử lý, chatbot chỉ nạp tối đa 6 tin nhắn gần nhất trong lịch sử hội thoại.
Ngoài ra, hệ thống triển khai cơ chế fallback nhiều tầng:
Gemini API
   ↓
Dynamic Response Templates
   ↓
TF-IDF Fallback
Cách tiếp cận này giúp chatbot duy trì khả năng hoạt động ổn định ngay cả khi dịch vụ LLM gặp lỗi hoặc không khả dụng.
3.6.8 Dynamic Fallback Templates
Trong trường hợp Gemini API không phản hồi hoặc xảy ra lỗi kết nối, hệ thống sẽ sử dụng các response template động để đảm bảo chatbot vẫn có thể trả lời người dùng.
Khác với template cố định, hệ thống sử dụng nhiều cách diễn đạt ngẫu nhiên nhằm tạo cảm giác tự nhiên hơn khi hội thoại.
Intent
Ví dụ phản hồi
greeting
“Xin chào! Tôi là trợ lý AI...”
recommendation
“Tôi nghĩ bạn sẽ thích...”
product_detail
“Đây là thông tin chi tiết về {name}...”
price_query
“{name} hiện có giá {price}đ”
compare
“Đây là so sánh giữa các sản phẩm...”
no_results
“Xin lỗi, tôi chưa tìm thấy sản phẩm phù hợp...”

 
Mỗi intent được xây dựng nhiều biến thể câu trả lời khác nhau nhằm:
Giảm cảm giác lặp lại khi hội thoại
Tăng trải nghiệm người dùng
Duy trì khả năng hoạt động khi LLM unavailable
Cơ chế fallback giúp hệ thống đảm bảo tính ổn định và khả năng phục vụ liên tục của chatbot trong môi trường thực tế.
3.7 Kết hợp Hybrid Model
3.7.1 Nguyên tắc kết hợp
Hệ thống Recommendation sử dụng mô hình Hybrid nhằm kết hợp ưu điểm của:
Deep Learning Recommendation
Knowledge Graph
RAG Semantic Retrieval
Điểm recommendation cuối cùng được tính theo công thức:
hybrid_score = 0.4 × lstm_score + 0.35 × graph_score + 0.25 × rag_score
Trong đó:
Thành phần
Vai trò
lstm_score
Khai thác chuỗi hành vi người dùng
graph_score
Khai thác quan hệ giữa user và sản phẩm
rag_score
Semantic retrieval theo ngữ nghĩa truy vấn

Trước khi kết hợp, toàn bộ score được normalize về khoảng [0,1] nhằm đảm bảo tính đồng nhất giữa các nguồn dữ liệu.
Cách tiếp cận hybrid giúp hệ thống tận dụng đồng thời:
Historical behavior
Product relationship
Semantic understanding
từ đó cải thiện chất lượng recommendation so với từng phương pháp riêng lẻ.
3.7.2 Tag-based User Profiling
Để tăng khả năng cá nhân hóa, hệ thống xây dựng hồ sơ sở thích người dùng (user profile) dựa trên dữ liệu hành vi thực tế.
Nguồn dữ liệu được sử dụng gồm:
Nguồn hành vi
Dữ liệu
ViewEvent
Sản phẩm đã xem
PurchaseEvent
Sản phẩm đã mua
UserBehavior
Các hành vi gần nhất

Từ mỗi sản phẩm người dùng tương tác, hệ thống trích xuất các tag như:
domain:book
category:fiction
Sau đó xây dựng frequency profile dựa trên số lần xuất hiện của từng tag.
Ví dụ:
profile = {
   "domain:book": 12,
   "category:fiction": 8,
   "domain:electronics": 3
}
Profile này phản ánh:
Lĩnh vực người dùng quan tâm
Category yêu thích
Mức độ ưu tiên theo tần suất tương tác
Thông tin này được sử dụng trong bước re-ranking để tăng tính cá nhân hóa của recommendation.
3.7.3 Personalization Boost
Sau khi Hybrid Engine sinh danh sách recommendation, hệ thống tiếp tục thực hiện re-ranking dựa trên user profile.
Điểm cuối cùng được tính theo công thức:
final_score = ai_score + personalization_boost × 0.2 − rank × 0.001
Trong đó:
Thành phần
Ý nghĩa
ai_score
Điểm từ Hybrid Engine
personalization_boost
Mức độ phù hợp với user profile
rank × 0.001
Tie-breaker giữ ổn định ranking

Giá trị personalization_boost được tính dựa trên tổng frequency của các tag trùng khớp giữa sản phẩm và user profile.
Ngoài ra:
Các sản phẩm người dùng đã mua trước đó sẽ bị loại khỏi recommendation.
Các sản phẩm phù hợp với sở thích người dùng sẽ được ưu tiên xếp hạng cao hơn.
Cơ chế này giúp recommendation phản ánh tốt hơn sở thích cá nhân thay vì chỉ dựa trên điểm AI ban đầu.
3.7.4 Fallback: Profile-first Recommendations
Trong một số trường hợp:
Người dùng mới chưa có nhiều dữ liệu
Mô hình Deep Learning chưa được train
Hybrid Engine chưa sinh được recommendation phù hợp
hệ thống sẽ chuyển sang cơ chế fallback recommendation dựa trên user profile.
Quy trình thực hiện:
Tính personalization_boost cho toàn bộ sản phẩm.
Sắp xếp sản phẩm theo điểm boost giảm dần.
Bổ sung recommendation bằng collaborative filtering dựa trên hành vi mua cùng.
Nếu vẫn chưa đủ số lượng recommendation, hệ thống sẽ bổ sung bằng các sản phẩm phổ biến.
Cách tiếp cận này giúp hệ thống:
Hạn chế cold-start problem
Đảm bảo luôn có recommendation trả về
Duy trì khả năng cá nhân hóa ngay cả khi thiếu dữ liệu huấn luyện
Nhờ đó, trải nghiệm recommendation của người dùng vẫn được đảm bảo trong các tình huống dữ liệu chưa đầy đủ hoặc hệ thống AI chưa sẵn sàng.

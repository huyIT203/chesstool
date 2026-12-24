# Game Tool

Menu chung cho cờ vua và cờ tướng. Thêm game mới bằng cách đăng ký module riêng trong `launcher.py`.

## Hình ảnh

<table>
  <tr>
    <td align="center"><img src="assets/image/chess2.png" width="360" alt="Gợi ý nước đi trên bàn cờ"></td>
    <td align="center"><img src="assets/image/chess.png" width="360" alt="Kết quả ván luyện tập với bot"></td>
  </tr>
</table>

## Tải và chạy trên Windows

1. [Tải Game Tool cho Windows](https://github.com/huyIT203/chesstool/releases/latest/download/GameTool-Windows.zip).
2. Giải nén toàn bộ tệp ZIP vào một thư mục có quyền ghi, sau đó mở **GameTool.exe** trong thư mục vừa giải nén. Giữ thư mục `_internal` cạnh file EXE vì thư mục này chứa hai engine và các thư viện đi kèm.
3. Chọn **Cờ vua** hoặc **Cờ tướng**. Ứng dụng tự chạy Stockfish hoặc Pikafish khi cần phân tích. Bản Windows đã bao gồm cả hai engine, mạng NNUE và Python.

[Tải mã nguồn Game Tool (ZIP)](https://github.com/huyIT203/chesstool/archive/refs/heads/main.zip)

## Kiểm thử

1. Mở bàn cờ luyện tập trên màn hình chính (bộ quân Neo của Chess.com hoặc bàn cờ cục bộ).
2. Chọn **Chọn bàn cờ và bắt đầu** rồi kéo đúng từ góc trên trái đến góc dưới phải của 64 ô.
3. Ứng dụng tự hiệu chỉnh, theo dõi và phân tích bằng Stockfish. Mũi tên hướng dẫn được bật sẵn và cập nhật khi thế cờ thay đổi.
4. Nếu cửa sổ ứng dụng che bàn cờ, nó sẽ chuyển vị trí hoặc thu nhỏ. Mở lại từ thanh tác vụ để xem ba nước đi và điểm đánh giá theo phía Trắng.
5. Với vị trí được nhận diện từ giữa ván, dùng **Đổi lượt** hoặc **Đồng bộ FEN** nếu cần chỉnh lượt đi và quyền nhập thành.

## Cờ tướng

Chọn **Cờ tướng** ở menu. Bàn cờ cục bộ hỗ trợ luyện tập với bot Pikafish hoặc hai người.

Để nhận diện website/ứng dụng khác:

1. Với một bộ quân mới, mở bàn ở thế khai cuộc rồi kéo vùng chọn bao quanh cả bàn và bốn quân ở góc. Tool tự căn lưới, xác định chiều và lưu bộ mẫu trong `xiangqi_templates/`.
2. Với bộ mẫu đã học, có thể chọn bàn giữa ván và chọn lượt hiện tại ngay trên cửa sổ chính.
3. Tool chỉ gợi ý khi ảnh đã ổn định. Nếu bỏ lỡ hai lượt liên tiếp, tool kiểm tra các khả năng bằng Pikafish và chỉ nối lịch sử khi tìm được đúng một chuỗi. Nếu cần đồng bộ lại, chọn lại vùng bàn.
4. Mỗi nước đã xác nhận được tự ghi vào `records/xiangqi/`. Bấm **Xem lại ván đã ghi** và chọn số nửa nước để xem từng thế. Điểm dương nghiêng về Đỏ. Nhãn chất lượng dựa trên mức giảm điểm theo phía vừa đi (từ 0,80 điểm là thiếu chính xác, từ 2,00 là sai lầm).

Engine dùng bản Windows trong thư mục `pikafish/`. [Pikafish](https://github.com/official-pikafish/Pikafish)

Dùng bàn cờ luyện tập cục bộ hoặc ván đã kết thúc để kiểm thử.

## Giới hạn MVP

- Hỗ trợ hiệu chỉnh tự động từ thế khai cuộc và nhận diện giữa ván với bộ quân Neo. Mẫu tham chiếu được lưu trong `reference-neo/`.
- Khi ảnh không đủ độ tin cậy, ứng dụng chờ ảnh rõ hơn và giữ nguyên FEN. Khi mất đồng bộ kéo dài hoặc có nhiều chuỗi nước đi phù hợp, nhập FEN đầy đủ rồi chọn **Đồng bộ FEN**. Ví dụ thế cờ sau `e4 e5` cũng có thể xuất hiện sau `e3 e5 e4`. Ảnh đơn lẻ không cho biết chắc chắn lượt đi, quyền nhập thành, bắt tốt qua đường hay lịch sử ván cờ.
- Các ngưỡng nhận diện được kiểm thử với ảnh SVG của bộ quân python-chess. Theme có quân khó phân biệt, họa tiết nền, hiệu ứng động hoặc vùng bị che có thể cần chọn theme đơn giản hơn hoặc hiệu chỉnh lại. Cần kiểm chứng thêm trên ảnh chụp màn hình thực tế của từng bộ quân.
- Vùng chụp hiện hỗ trợ màn hình chính. Tránh để cửa sổ ứng dụng che vùng này trong khi theo dõi.
- Tự động phân tích thế cờ đã xác nhận và vẽ mũi tên hướng dẫn.

# Game Tool

Menu chung cho cờ vua và cờ tướng. Thêm game mới bằng cách đăng ký module riêng trong `launcher.py`.

## Tải về cho Windows

[Tải Game Tool cho Windows](https://github.com/huyIT203/chesstool/releases/latest/download/GameTool-Windows.zip) — giải nén toàn bộ rồi mở GameTool.exe. Tải engine riêng theo hướng dẫn bên dưới.

[Tải mã nguồn Game Tool (ZIP)](https://github.com/huyIT203/chesstool/archive/refs/heads/main.zip)

1. Giải nén tệp ZIP vào một thư mục.
2. Cài Python 3.12 hoặc 3.13 từ [python.org](https://www.python.org/downloads/windows/) và chọn **Add Python to PATH**.
3. Mở PowerShell trong thư mục đã giải nén, chạy `python -m pip install -r requirements.txt`, rồi nhấp đúp `run.bat`.
4. Tải [Stockfish](https://stockfishchess.org/download/) và [Pikafish](https://github.com/official-pikafish/Pikafish/releases) riêng để dùng tính năng phân tích. Giải nén Stockfish vào `stockfish/` và Pikafish vào `pikafish/` cạnh `launcher.py`. Pikafish cần tệp mạng NNUE đi kèm bản phát hành.

## Cấu trúc source

```text
launcher.py                         # Khởi tạo ứng dụng và đăng ký game
game_tool/
  config.py                         # Đường dẫn dữ liệu và engine
  shared/
    infrastructure/                 # Chụp màn hình và nhận ảnh từ tab
    presentation/                   # Menu, vùng chọn, overlay, theme
  games/
    chess/
      domain.py                     # Thế cờ, tọa độ và nước đi hợp lệ
      application.py                # Xác nhận và theo dõi thế cờ
      infrastructure/               # OpenCV, Stockfish, lịch sử, tab
      presentation/                 # Cửa sổ, bàn cờ, xem lại, worker
    xiangqi/
      domain.py                     # Thế cờ và tọa độ cờ tướng
      application.py                # Trạng thái ván và nước đi đã xác nhận
      infrastructure/               # OpenCV, Pikafish
      presentation/                 # Cửa sổ và bàn cờ tướng
tests/                              # Kiểm thử hồi quy và engine
```

Domain và application không phụ thuộc PySide6, OpenCV hoặc engine. Các công cụ truy cập hệ thống và engine được đặt ở infrastructure; presentation quản lý hiển thị và tác vụ nền. Khi thêm game, tạo package riêng trong `game_tool/games/` và đăng ký cửa sổ của game đó trong launcher. 

Màu giao diện dùng chung trong `game_tool/shared/palette.py`: Butter Cream `#F5E8D0`, Forest Green `#173F32`, Hot Pink `#FF3EA5`. Theme Qt nằm trong `shared/presentation/theme.py`.

Ứng dụng Windows viết bằng Python để nhận diện bàn cờ trên màn hình bằng MSS và OpenCV, theo dõi trạng thái bằng python-chess và phân tích thế cờ bằng Stockfish.

## Chạy ứng dụng

Sử dụng Python 3.12 hoặc 3.13. Nếu Python đã được cài trong thư mục dự án:

Nhấp đúp `run.bat` để mở ứng dụng. Hoặc chạy bằng PowerShell:

```powershell
.\.python\python.exe -m pip install -r requirements.txt
.\.python\python.exe launcher.py
```

Nếu dùng Python hệ thống, thay `.\.python\python.exe` bằng `python`.

Tải Stockfish từ [trang chính thức](https://stockfishchess.org/download/), giải nén và chọn file `.exe` trong ứng dụng. Nếu giải nén vào thư mục `stockfish/` cạnh `app.py`, ứng dụng sẽ tự tìm engine.

## Kiểm thử

1. Mở bàn cờ luyện tập trên màn hình chính (bộ quân Neo của Chess.com hoặc bàn cờ cục bộ).
2. Chọn **Chọn bàn cờ và bắt đầu** rồi kéo đúng từ góc trên trái đến góc dưới phải của 64 ô.
3. Ứng dụng tự hiệu chỉnh, theo dõi và phân tích bằng Stockfish. Mũi tên hướng dẫn được bật sẵn và cập nhật khi thế cờ thay đổi.
4. Nếu cửa sổ ứng dụng che bàn cờ, nó sẽ chuyển vị trí hoặc thu nhỏ. Mở lại từ thanh tác vụ để xem ba nước đi và điểm đánh giá theo phía Trắng.
5. Với vị trí được nhận diện từ giữa ván, dùng **Đổi lượt** hoặc **Đồng bộ FEN** nếu cần chỉnh lượt đi và quyền nhập thành.

## Ghi và xem lại thế cờ

Bấm **Bắt đầu ghi** trước hoặc trong khi theo dõi bàn cờ. Chess Tool lưu các thế cờ đã xác nhận và các nước đi khôi phục được vào thư mục `records/`. Bấm **Dừng ghi** để kết thúc bản ghi, sau đó **Xem lại** để chọn bản ghi theo thời gian và tiến/lùi từng nước. Các bản ghi tồn tại sau khi đóng ứng dụng; gợi ý và đánh giá được đính kèm nếu đã có kết quả tại thời điểm ghi.

Các chức năng hiệu chỉnh, FEN, chọn Stockfish, theo dõi tab trình duyệt và bàn cờ luyện tập nằm trong **Tùy chọn nâng cao**.

## Cờ tướng

Chọn **Cờ tướng** ở menu. Bàn cờ cục bộ hỗ trợ luyện tập với bot Pikafish hoặc hai người.

Để nhận diện website/ứng dụng khác:

1. Với một bộ quân mới, mở bàn ở thế khai cuộc rồi kéo vùng chọn bao quanh cả bàn và bốn quân ở góc. Tool tự căn lưới, xác định chiều và lưu bộ mẫu trong `xiangqi_templates/`.
2. Với bộ mẫu đã học, có thể chọn bàn giữa ván và chọn lượt hiện tại ngay trên cửa sổ chính.
3. Tool chỉ gợi ý khi ảnh đã ổn định. Nếu bỏ lỡ hai lượt liên tiếp, tool kiểm tra các khả năng bằng Pikafish và chỉ nối lịch sử khi tìm được đúng một chuỗi. Nếu cần đồng bộ lại, chọn lại vùng bàn.
4. Mỗi nước đã xác nhận được tự ghi vào `records/xiangqi/`. Bấm **Xem lại ván đã ghi** và chọn số nửa nước để xem từng thế. Điểm dương nghiêng về Đỏ. Nhãn chất lượng dựa trên mức giảm điểm theo phía vừa đi (từ 0,80 điểm là thiếu chính xác, từ 2,00 là sai lầm).

Engine dùng bản Windows trong thư mục `pikafish/`. [Pikafish](https://github.com/official-pikafish/Pikafish)

Dùng bàn cờ luyện tập cục bộ hoặc ván đã kết thúc để kiểm thử.

Chạy kiểm thử hồi quy tự động trên ảnh SVG mô phỏng (không cần mở bàn cờ hay Stockfish):

```powershell
.\.python\python.exe -m unittest discover -s tests -v
```

Bộ kiểm thử bao gồm bốn bảng màu, hai chiều nhìn, ba kích thước, tô sáng nước vừa đi, nhiễu và che ô, hiệu chỉnh sai, nhập thành, bắt tốt qua đường, phong cấp, khôi phục nước đi và đồng bộ FEN thủ công trên giao diện offscreen.

## Giới hạn MVP

- Hỗ trợ hiệu chỉnh tự động từ thế khai cuộc và nhận diện giữa ván với bộ quân Neo. Mẫu tham chiếu được lưu trong `reference-neo/`.
- Khi ảnh không đủ độ tin cậy, ứng dụng chờ ảnh rõ hơn và giữ nguyên FEN. Khi mất đồng bộ kéo dài hoặc có nhiều chuỗi nước đi phù hợp, nhập FEN đầy đủ rồi chọn **Đồng bộ FEN**. Ví dụ thế cờ sau `e4 e5` cũng có thể xuất hiện sau `e3 e5 e4`. Ảnh đơn lẻ không cho biết chắc chắn lượt đi, quyền nhập thành, bắt tốt qua đường hay lịch sử ván cờ.
- Các ngưỡng nhận diện được kiểm thử với ảnh SVG của bộ quân python-chess. Theme có quân khó phân biệt, họa tiết nền, hiệu ứng động hoặc vùng bị che có thể cần chọn theme đơn giản hơn hoặc hiệu chỉnh lại. Cần kiểm chứng thêm trên ảnh chụp màn hình thực tế của từng bộ quân.
- Vùng chụp hiện hỗ trợ màn hình chính. Tránh để cửa sổ ứng dụng che vùng này trong khi theo dõi.
- Tự động phân tích thế cờ đã xác nhận và vẽ mũi tên hướng dẫn.

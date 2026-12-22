Với mỗi design pattern trong 10 pattern, phải làm đủ 3 output:
    Ví dụ thực tế bằng hình ảnh, cách dùng unit test và code sample. 
    Ví dụ thực tế trong framework, ví dụ .NET. 
    Bài tập nâng cao: code và unit test.

**I. Creational Patterns (Khởi tạo)**

**1. Singleton** 

Singleton giải quyết cùng 1 lúc 2 vấn đề như sau

- Đảm bảo 1 class chỉ có đúng một instance
    - Cơ chế hoạt động: Giả sử đã tạo một object (đối tượng), sau đó lại tạo ra một object mới. Thay vì nhận về một object mới, sẽ nhận lại chính object đã tạo trước đó. Trong Singleton thì object chính là instance (instance là một đối tượng cụ thể được tại ra từ class và có dữ liệu riêng)
- Cung cấp một global point (điểm truy cập toàn cục) tới instance đó

Singleton dùng khi có đúng 1 bản là yêu cầu bắt buộc hoặc hợp lý và nhiều chỗ trong chương trình cần truy cập bản đó ví dụ điển hình là:
- config/settings - cấu hình đọc 1 lần cả ứng dụng dùng chung
- logger - mọi module ghi log vào 1 chỗ

***1.1 Ví dụ thực tế bằng hình ảnh, cách sử dụng unit test, và code example***
    + Ví dụ một database Connection Manager (thành phần quản lý các kết nối tới database, chịu trách nhiệm mở, cấp và đóng connection cho phần còn lại của ứng dụng) dùng một instance thay vì tạo nhiều connection

    ![Singleton: nhiều client cùng dùng một instance](images/singleton.png)

    + Cách sử dụng unit test
        -Singleton có 2 cam kết cần kiểm tra là tạo nhiều lần chỉ ra một instance và mọi nơi dùng chung một tài nguyên
        -Vì vậy unit test sẽ cần test 2 chức năng này bằng cách tạo ra 2 hàm riêng và khi chạy pytest ra 2 passed là đúng còn failed là Singleton bị lỗi
    + Code Sample
    Ví dụ code với ví dụ bên trên, một database Connection Manager (thành phần quản lý các kết nối tới database, chịu trách nhiệm mở, cấp và đóng connection cho phần còn lại của ứng dụng) dùng một instance thay vì tạo nhiều connection
    ```python
    class ConnectionManager: #Khai báo class
        _instance = None # biến duy nhất, ban đầu đặt None vì chưa tạo gì

        def __new__(cls): #Hàm đảm bảo chỉ có một object connection duy nhất           
            if cls._instance is None: #kiểm tra xem có object chưa
                cls._instance = super().__new__(cls) #Nếu chưa có tạo object thật, cất vào instance
                cls._instance.connection = None #trạng thái chưa có connection
            return cls._instance #trả về object mới tạo hoặc đã có

        #Hàm xin connection
        def get_connection(self):
            if self.connection is None:
                self.connection = "connection tới database"
            return self.connection

        #Hàm đóng connection
        def close(self):
            self.connection = None   

    # Gọi tạo hai lần thì có ra cùng một object không. Đúng thì đạt, nghĩa là class đảm bảo chỉ có một instance.             
    def test_same_instance():
        assert ConnectionManager()is ConnectionManager()

    #xin connection qua hai lần tạo manager thì có ra cùng một connection không. Đúng thì đạt, nghĩa là cả ứng dụng dùng chung một connection thay vì mở nhiều cái.
    def test_share_connection():
        assert ConnectionManager().get_connection() is ConnectionManager().get_connection()    
    ```             
***1.2 Ví dụ thực tế trong framework***

+ Framework Python (FastAPI): Singleton được áp dụng trong dự án ở file [config.py](../ev-charging-platform/backend/app/config.py#L48)

```python
# config.py: tạo instance duy nhất
class Settings(BaseSettings):
    database_url: str = "postgresql://ev:ev@localhost:5432/ev"
    ...

settings = Settings()

# file khác: dùng lại cùng instance
from app.config import settings
```

Python chỉ nạp một module một lần, nên object `settings` tạo ở cuối `config.py` được mọi file `import` dùng chung. Không cần `__new__` hay `_instance`. Django cũng làm tương tự với `django.conf.settings`.

***1.3 Bài tập nâng cao: code và unit test***

Đề bài: Viết class `Logger` dùng làm nơi ghi log chung cho cả ứng dụng, áp dụng Singleton, và đảm bảo hoạt động đúng khi nhiều thread chạy cùng lúc.

Yêu cầu:
    1. `Logger` là Singleton: tạo bao nhiêu lần cũng chỉ có một instance.
    2. Có hàm `log(message)` ghi message vào một danh sách bên trong `Logger`.
    3. Có hàm `get_logs()` trả về danh sách các message đã ghi.
    4. Khi 20 thread cùng tạo `Logger`, tất cả phải nhận cùng một instance.
    5. Khi 20 thread cùng gọi `log(...)`, danh sách phải có đúng 20 message, không mất message nào.

Yêu cầu unit test:
    1. Tạo `Logger` hai lần, hai object là một.
    2. 20 thread cùng tạo `Logger`, chỉ có một instance.
    3. 20 thread cùng ghi log, `get_logs()` có đúng 20 message.
    4. Reset `Logger` trước mỗi test để các test không ảnh hưởng nhau.

+ Gợi ý: `threading.Lock` giúp chỉ một thread được vào đoạn code tạo instance tại một thời điểm.

+ Câu hỏi cuối bài: Nếu bỏ `Lock` đi, chuyện gì có thể xảy ra, và vì sao?

```python
import threading
import pytest

class logger:
    _instance = None #chỗ cất instance duy nhất
    _lock = threading.Lock() #khóa dùng chung cho mọi thread

    #Singleton
    def __new__(cls): 
        with cls._lock: #chỉ cho 1 thread đi vào khối bên dưới tại 1 thời điểm
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._logs = []
        return cls._instance

    def log(self, message): #Ghi 1 dòng log
        with self._lock:
            self._logs.append(message)

    def get_logs(self): #lấy danh sách log
        return list(self._logs)

#Chạy tự động trước mỗi test, mỗi test bắt đầu với logger mới không dính log test trước
@pytest.fixture(autouse=True) 
def reset_logger():
    Logger._instance = None

# Tạo 20 thread, mỗi thread chạy theo target với số thứ tự
def run_in_threads(target, count=20): 
    threads = [threading.Thread(target=target, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

# Test khẳng định cùng một object
def test_same_instance():
    assert Logger() is Logger()

#20 thread cùng tạo Logger cho vào danh sách instances    
def test_same_instance():
    instance = []
    run_in_threads(lambda i: instances.append(Logger()))
    assert len({id(item) for item in instances})==1

#20 threads cùng ghi logs và khẳng định có đúng 20 dòng
def test_threads_write_all_logs():
    run_in_threads(lambda i: Logger().log(f"message{i}"))
    assert len(Logger().get_logs()) == 20
```python

Bỏ Lock thì hai thread có thể cùng thấy _instance is None trước khi bên kia kịp gán, nên cùng tạo, ra hai instance, và log bị chia vào hai danh sách. Lỗi này chỉ xảy ra khi thời điểm trùng nhau, nên test có thể lúc đạt lúc không. Đây là loại lỗi khó tìm.

**2. Factory Method**



3. Builder
4. Adapter
5. Decorator
6. Facade
7. Strategy
8. Observer
9. State
10. Command
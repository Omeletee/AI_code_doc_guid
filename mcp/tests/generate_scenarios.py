import os

SCENARIO_DIR = "tests/scenarios"

def create_file(filename, content):
    # Use absolute path to ensure correct location: tests/scenarios
    base_dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base_dir, "scenarios", filename)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

def generate():
    # 1. 基础工具 (被广泛引用)
    create_file("utils/logger.py", """
class Logger:
    def log(self, msg):
        print(f"[LOG] {msg}")

def format_date():
    print("Formatting date")
""")

    create_file("utils/math_ops.py", """
class Calculator:
    def add(self, a, b):
        print("Adding")
        return a + b

def multiply(a, b):
    print("Multiplying")
    return a * b
""")

    # 2. 核心业务 (引用基础工具)
    create_file("core/user_service.py", """
from utils.logger import Logger
from utils.math_ops import Calculator

class UserService:
    def __init__(self):
        self.logger = Logger()
        self.calc = Calculator()

    def create_user(self, name):
        self.logger.log(f"Creating user {name}")
        print("User created")
""")

    create_file("core/order_service.py", """
from utils.logger import Logger
from core.user_service import UserService

class OrderService:
    def __init__(self):
        self.logger = Logger()
        self.user_service = UserService()

    def place_order(self, user, item):
        self.logger.log(f"Order placed for {item}")
        print("Order placed")
""")

    # 3. 主干脚本 (引用核心业务)
    create_file("main_app.py", """
from core.user_service import UserService
from core.order_service import OrderService
from utils.logger import format_date

class App:
    def run(self):
        format_date()
        u = UserService()
        u.create_user("Alice")
        o = OrderService()
        o.place_order("Alice", "Book")

if __name__ == "__main__":
    app = App()
    app.run()
""")

    # 4. 孤岛脚本 (无引用)
    create_file("isolated/script_a.py", """
class IsolatedA:
    def do_nothing(self):
        print("I am isolated A")
""")

    create_file("isolated/script_b.py", """
class IsolatedB:
    def lonely(self):
        print("I am isolated B")
""")

    # 5. 循环依赖脚本 (A -> B -> C -> A)
    # 注意：Python 运行时会报错，但静态分析应该能识别
    # 我们使用顶层 import 模拟显式依赖，虽然这会导致运行时循环导入错误，但测试的是静态分析能力
    create_file("circular/module_a.py", """
import circular.module_b

class ClassA:
    def call_b(self):
        print("A calling B")
""")

    create_file("circular/module_b.py", """
import circular.module_c

class ClassB:
    def call_c(self):
        print("B calling C")
""")

    create_file("circular/module_c.py", """
import circular.module_a

class ClassC:
    def call_a(self):
        print("C calling A")
""")

    # 6. 复杂继承与多重引用
    create_file("complex/base.py", """
class BaseEntity:
    def save(self):
        print("Saved")
""")

    create_file("complex/derived.py", """
from complex.base import BaseEntity
from utils.logger import Logger

class Product(BaseEntity):
    def __init__(self):
        self.logger = Logger()
        
    def save(self):
        self.logger.log("Saving product")
        super().save()
""")

if __name__ == "__main__":
    generate()
    print(f"Generated scenarios.")

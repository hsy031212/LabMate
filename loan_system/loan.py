"""LabMate equipment loan and return website backed by SQLite."""
import argparse
import ast
import csv
import re
import sqlite3
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from datetime import date, datetime
from fcntl import LOCK_EX, flock
from pathlib import Path
from secrets import compare_digest, token_hex
from uuid import uuid4
from zoneinfo import ZoneInfo

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
CSV_PATH = DATA_DIR / "loans.csv"
DB_PATH = DATA_DIR / "loans.sqlite3"
CLASSES_PATH = DATA_DIR / "classes.csv"
LEGACY_HEADER = ["조 번호", "구분", "물품 이름", "수량"]
LEGACY_SHORT_HEADER = ["조 번호", "구분", "수량"]
CSV_HEADER = [
    "대여 번호", "조 번호", "대여자 이름", "학번", "전화번호", "물품 이름",
    "대여 수량", "반납 수량", "대여일", "반납 예정일", "최근 반납일",
]
KOREAN_NAMES = {
    "7_seg": ("7세그먼트",),
    "arduino_mega": ("아두이노 메가",),
    "arduino_mini": ("아두이노 미니",),
    "arduino_nano": ("아두이노 나노",),
    "arduino_uno": ("아두이노 우노",),
    "battery_9v": ("9V 배터리", "9V 건전지"),
    "bluetooth": ("블루투스", "블루투스 모듈"),
    "breadboard": ("브레드보드", "빵판"),
    "button": ("버튼",),
    "buzzer": ("부저",),
    "capacitor": ("커패시터", "콘덴서"),
    "dc_motor": ("DC 모터", "직류 모터"),
    "dht": ("온습도 센서",),
    "display": ("디스플레이",),
    "esp_wifi": ("와이파이 모듈",),
    "fan": ("팬",),
    "flame_sensor": ("화염 센서",),
    "gaz": ("가스 센서",),
    "h_bridge": ("H 브리지",),
    "ir_receiver": ("적외선 수신기",),
    "ir_sensor": ("적외선 센서",),
    "joystick": ("조이스틱",),
    "keypad": ("키패드",),
    "lcd_oled": ("OLED", "OLED 디스플레이"),
    "ldr": ("조도 센서",),
    "led_matrix": ("LED 매트릭스",),
    "lilypad": ("릴리패드",),
    "lipo": ("리포 배터리", "리튬 폴리머 배터리"),
    "pile": ("건전지",),
    "pir": ("PIR 센서",),
    "potentiometer": ("가변 저항",),
    "power_module": ("전원 모듈",),
    "prototype_pcb": ("만능 기판",),
    "relai": ("릴레이",),
    "rfid": ("RFID 모듈",),
    "rtc": ("RTC 모듈",),
    "servo": ("서보", "서보 모터", "servo motor"),
    "soil_moisture": ("토양 수분 센서",),
    "solar_panel": ("태양광 패널",),
    "sound": ("소리 센서", "사운드 센서"),
    "speaker": ("스피커",),
    "stepper_driver": ("스텝 모터 드라이버",),
    "stepper_motor": ("스텝 모터", "스테퍼 모터"),
    "support_pile": ("건전지 홀더",),
    "switch": ("스위치",),
    "ultrasonic": ("초음파 센서",),
}


@dataclass(frozen=True)
class Loan:
    loan_id: str
    group: int
    borrower: str
    student_id: str
    phone: str
    item: str
    quantity: int
    returned: int
    borrowed_on: date | None
    due_on: date | None
    last_returned_on: date | None

    @property
    def remaining(self):
        return self.quantity - self.returned

    def db_values(self):
        return (
            self.loan_id, self.group, self.borrower, self.student_id, self.phone,
            self.item, self.quantity, self.returned,
            *(value.isoformat() if value else None
              for value in (self.borrowed_on, self.due_on, self.last_returned_on)),
        )


class LoanConflict(ValueError):
    pass


def today():
    return datetime.now(ZoneInfo("Asia/Seoul")).date()


def catalog():
    class_text = CLASSES_PATH.read_text(encoding="utf-8-sig").strip()
    classes = ast.literal_eval(class_text.removeprefix("Classes:").strip())
    if not isinstance(classes, dict) or not all(isinstance(item, str) for item in classes.values()):
        raise ValueError("classes.csv의 물품 목록을 확인하세요.")
    return {item: KOREAN_NAMES.get(item, (item,))[0] for item in classes.values()}


def normalize_name(name):
    return re.sub(r"[\s_-]+", "", name).casefold()


DETECTED_ITEM_ALIASES = {normalize_name(alias): normalize_name(name)
                         for name, names in KOREAN_NAMES.items() for alias in names}


def detected_item_key(name):
    key = normalize_name(name)
    return DETECTED_ITEM_ALIASES.get(key, key)


def parse_borrow_items(text):

    aliases = {}
    for item in catalog():
        for name in (item, *KOREAN_NAMES.get(item, ())):
            aliases[normalize_name(name)] = item

    items = []
    end = 0
    for match in re.finditer(r"([+-]?[0-9]+)\s*개", text):
        name = text[end:match.start()].strip(" \t,;/+")
        item = aliases.get(normalize_name(name))
        if item is None and items:
            name = re.sub(r"^(?:그리고|하고|랑|와|과|및)\s*", "", name).lstrip(" \t,;/+")
            item = aliases.get(normalize_name(name))
        if item is None:
            raise ValueError(f"물품 이름을 확인하세요. {name or '이름 없음'}")
        items.append((item, match.group(1)))
        end = match.end()

    tail = text[end:].strip(" \t,.!?")
    if not items or (tail and not re.fullmatch(r"(?:을|를)?\s*(?:빌[가-힣]*|대여[가-힣]*)", tail)):
        raise ValueError("물품 이름과 수량을 입력하세요. 예시 아두이노우노 2개 서보모터 1개")
    return items


def positive_int(value, label):
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label}에 1 이상의 정수를 입력하세요.") from None
    if number < 1:
        raise ValueError(f"{label}에 1 이상의 정수를 입력하세요.")
    return number


def required_text(value, label, limit):
    value = value.strip()
    if not 1 <= len(value) <= limit or not value.isprintable():
        raise ValueError(f"{label}에 1~{limit}자를 입력하세요.")
    return value


def parse_date(value, label):
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{label}을(를) 날짜 형식으로 입력하세요.") from None


class LoanStore:
    def __init__(self, path=DB_PATH, *, legacy_path=None):
        self.path = Path(path)
        self.legacy_path = Path(legacy_path) if legacy_path else (CSV_PATH if self.path == DB_PATH else None)

    @contextmanager
    def _locked(self):
        if not self.path.exists():
            self.path.touch(mode=0o600, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("BEGIN IMMEDIATE")
            if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                self._initialize(db)
            yield db

    def _initialize(self, db):
        db.execute("""CREATE TABLE loans (
            loan_id TEXT PRIMARY KEY, group_number INTEGER NOT NULL, borrower TEXT NOT NULL,
            student_id TEXT NOT NULL, phone TEXT NOT NULL, item TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            returned INTEGER NOT NULL CHECK (returned BETWEEN 0 AND quantity),
            borrowed_on TEXT, due_on TEXT, last_returned_on TEXT
        )""")
        db.execute("""CREATE TABLE loan_returns (
            return_id INTEGER PRIMARY KEY, loan_id TEXT NOT NULL REFERENCES loans(loan_id),
            quantity INTEGER NOT NULL CHECK (quantity > 0), returned_on TEXT NOT NULL
        )""")
        if self.legacy_path is not None and self.legacy_path.is_file():
            lock_path = self.legacy_path.with_name(f".{self.legacy_path.name}.lock")
            with lock_path.open("a") as lock:
                flock(lock, LOCK_EX)
                self._insert(db, self._read_csv(self.legacy_path))
        db.execute("PRAGMA user_version = 1")

    @staticmethod
    def _insert(db, loans):
        db.executemany("INSERT INTO loans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (loan.db_values() for loan in loans))

    def _read(self, db):
        return [self._read_loan(row) for row in db.execute("SELECT * FROM loans ORDER BY rowid")]

    def _read_csv(self, path):
        try:
            file = path.open(encoding="utf-8-sig", newline="")
        except FileNotFoundError:
            return []

        loans = []
        with file:
            reader = csv.reader(file, strict=True)
            try:
                header = next(reader, None)
                if header is None:
                    return loans
                if header not in (CSV_HEADER, LEGACY_HEADER, LEGACY_SHORT_HEADER):
                    raise ValueError(f"{path.name}의 열 이름을 확인하세요.")
                for row in reader:
                    if not row:
                        continue
                    try:
                        if len(row) != len(header):
                            raise ValueError("열 수가 올바르지 않습니다.")
                        if header == CSV_HEADER:
                            loans.append(self._read_loan(row))
                        else:
                            if header == LEGACY_SHORT_HEADER:
                                row.insert(2, "미분류")
                            self._apply_legacy_row(loans, row)
                    except ValueError as error:
                        raise ValueError(f"{path.name} {reader.line_num}행을 확인하세요. {error}") from error
            except csv.Error as error:
                raise ValueError(f"{path.name} {reader.line_num}행의 CSV 형식을 확인하세요.") from error

        if len({loan.loan_id for loan in loans}) != len(loans):
            raise ValueError(f"{path.name}에 중복된 대여 번호가 있습니다.")
        return loans

    @staticmethod
    def _read_loan(row):
        loan_id, group, borrower, student_id, phone, item, quantity, returned, *dates = row
        group = positive_int(group, "조 번호")
        quantity = positive_int(quantity, "대여 수량")
        try:
            returned = int(returned)
            borrowed_on, due_on, last_returned_on = (
                date.fromisoformat(value) if value else None for value in dates
            )
        except ValueError:
            raise ValueError("반납 수량과 날짜 형식을 확인하세요.") from None
        if not loan_id or not item or not 0 <= returned <= quantity:
            raise ValueError("대여 번호, 물품 이름, 반납 수량을 확인하세요.")
        if borrowed_on and ((due_on and due_on < borrowed_on) or
                            (last_returned_on and last_returned_on < borrowed_on)):
            raise ValueError("대여일보다 앞선 날짜가 있습니다.")
        return Loan(loan_id, group, borrower, student_id, phone, item, quantity, returned,
                    borrowed_on, due_on, last_returned_on)

    @staticmethod
    def _apply_legacy_row(loans, row):
        group, action, item, quantity = row
        group = positive_int(group, "조 번호")
        quantity = positive_int(quantity, "수량")
        item = item.strip() or "미분류"
        if action == "대여":
            loans.append(Loan(uuid4().hex, group, "", "", "", item, quantity, 0, None, None, None))
            return
        if action != "반납":
            raise ValueError("기존 기록의 구분을 확인하세요.")
        for index, loan in enumerate(loans):
            if loan.group == group and loan.item == item and loan.remaining:
                amount = min(loan.remaining, quantity)
                loans[index] = replace(loan, returned=loan.returned + amount)
                quantity -= amount
                if not quantity:
                    return
        raise ValueError("기존 반납 수량이 대여 수량을 초과합니다.")

    def list_loans(self):
        with self._locked() as db:
            return self._read(db)

    def register(self, *, group, borrower, student_id, phone, borrowed_on, due_on, items,
                 detected_items=None, before_write=None):
        group = positive_int(group, "조 번호")
        borrower = required_text(borrower, "대여자 이름", 50)
        student_id = required_text(student_id, "학번", 32)
        phone = required_text(phone, "전화번호", 30)
        if not re.fullmatch(r"\+?[0-9() -]+", phone) or not 7 <= sum(c.isdigit() for c in phone) <= 15:
            raise ValueError("전화번호를 확인하세요. 예시 010-1234-5678")
        borrowed_on = parse_date(borrowed_on, "대여일")
        due_on = parse_date(due_on, "반납 예정일")
        if due_on < borrowed_on:
            raise ValueError("반납 예정일은 대여일과 같거나 이후여야 합니다.")

        quantities = Counter()
        names = catalog() if detected_items is None else detected_items
        for item, quantity in items:
            if item not in names:
                raise ValueError("목록에서 대여할 물품을 선택하세요.")
            quantities[item] += positive_int(quantity, "대여 수량")
        if not quantities:
            raise ValueError("대여할 물품을 추가하세요.")

        added = [Loan(uuid4().hex, group, borrower, student_id, phone, item, quantity, 0,
                      borrowed_on, due_on, None) for item, quantity in quantities.items()]
        with self._locked() as db:
            if before_write is not None:
                before_write()
            self._insert(db, added)
        return added

    def record_returns(self, entries):
        requested = {}
        for loan_id, quantity, expected_returned in entries:
            if loan_id in requested:
                raise ValueError("동일한 대여 기록은 한 번만 선택하세요.")
            requested[loan_id] = (positive_int(quantity, "반납 수량"), expected_returned)
        if not requested:
            raise ValueError("반납할 물품의 수량을 입력하세요.")

        with self._locked() as db:
            return self._apply_returns(db, self._read(db), requested, today())

    def record_detected_returns(self, *, group, student_id, items, before_write=None, eligible=None):
        group = positive_int(group, "조 번호")
        student_id = required_text(student_id, "학번", 32)

        pending = Counter()
        for name, quantity in items:
            pending[detected_item_key(name)] += positive_int(quantity, "반납 수량")
        if not pending:
            raise ValueError("반납할 물품을 선택하세요.")

        with self._locked() as db:
            loans = self._read(db)
            requested = {}
            returned_on = today()
            for loan in sorted(loans, key=lambda loan: loan.borrowed_on or date.min):
                if loan.group != group or loan.student_id != student_id or not loan.remaining:
                    continue
                if eligible is not None and not eligible(loan):
                    continue
                if loan.borrowed_on and loan.borrowed_on > returned_on:
                    continue
                key = detected_item_key(loan.item)
                quantity = min(loan.remaining, pending[key])
                if quantity:
                    requested[loan.loan_id] = (quantity, str(loan.returned))
                    pending[key] -= quantity
            if any(pending.values()):
                raise ValueError("해당 조·학번의 미반납 수량보다 많거나 일치하는 대여 기록이 없습니다.")
            return self._apply_returns(db, loans, requested, returned_on, before_write=before_write)

    @staticmethod
    def _apply_returns(db, loans, requested, returned_on, *, before_write=None):
        updated_loans = []
        for loan in loans:
            if loan.loan_id not in requested:
                continue
            quantity, expected_returned = requested[loan.loan_id]
            if str(loan.returned) != expected_returned:
                raise LoanConflict("반납 수량이 변경되었습니다. 현재 미반납 수량을 확인하세요.")
            if quantity > loan.remaining:
                raise ValueError(f"{loan.item} 반납 요청이 미반납 수량보다 {quantity - loan.remaining}개 많습니다.")
            if loan.borrowed_on and returned_on < loan.borrowed_on:
                raise ValueError("대여일 이후에 반납할 수 있습니다.")
            updated_loans.append(replace(loan, returned=loan.returned + quantity, last_returned_on=returned_on))
        if len(updated_loans) != len(requested):
            raise LookupError("해당 대여 기록을 찾을 수 없습니다.")
        if before_write is not None:
            before_write()
        db.executemany("UPDATE loans SET returned = ?, last_returned_on = ? WHERE loan_id = ?",
                       ((loan.returned, returned_on.isoformat(), loan.loan_id) for loan in updated_loans))
        db.executemany("INSERT INTO loan_returns (loan_id, quantity, returned_on) VALUES (?, ?, ?)",
                       ((loan.loan_id, requested[loan.loan_id][0], returned_on.isoformat()) for loan in updated_loans))
        return updated_loans

    def outstanding_by_item(self, group, *, student_id=None):
        """Return unreturned quantities keyed by YOLO class for check_materials."""
        group = positive_int(group, "조 번호")
        quantities = Counter()
        for loan in self.list_loans():
            if loan.group == group and loan.remaining and (student_id is None or loan.student_id == student_id):
                quantities[loan.item] += loan.remaining
        return dict(quantities)


def create_app():
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=token_hex(32),
        TRUSTED_HOSTS=["127.0.0.1", "localhost", "[::1]"],
        MAX_CONTENT_LENGTH=65536,
        SESSION_COOKIE_SAMESITE="Strict",
    )
    store = LoanStore()

    def csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = token_hex(32)
        return session["csrf_token"]

    @app.before_request
    def check_form_token():
        if request.method == "POST":
            expected = session.get("csrf_token")
            supplied = request.form.get("csrf_token", "")
            if not expected or not compare_digest(expected.encode(), supplied.encode()):
                abort(400, "페이지를 새로고침한 후 다시 제출하세요.")

    @app.after_request
    def response_headers(response):
        if response.mimetype in {"text/html", "application/json"}:
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        return response

    def borrow_page(*, fields=None, item_rows=None, error=None, status=200):
        active = [loan for loan in store.list_loans() if loan.remaining]
        return render_template(
            "index.html", section="borrow", names=catalog(), csrf_token=csrf_token(),
            fields=fields if fields is not None else {"borrowed_on": today().isoformat()},
            item_rows=item_rows or [("", "1")], active=active, error=error,
            active_groups=len({loan.group for loan in active}),
            active_quantity=sum(loan.remaining for loan in active),
        ), status

    def lookup_page(section, *, error=None, status=200):
        group = request.args.get("group", "").strip()
        loans = store.list_loans()
        if group:
            try:
                group_number = positive_int(group, "조 번호")
                loans = [loan for loan in loans if loan.group == group_number]
            except ValueError as exc:
                loans, error, status = [], str(exc), 400
        if section == "returns":
            loans = [loan for loan in loans if loan.remaining]
        return render_template(
            "index.html", section=section, names=catalog(), group=group, loans=loans,
            csrf_token=csrf_token(), error=error, today=today(),
        ), status

    @app.get("/")
    def borrow():
        return borrow_page()

    @app.post("/loans")
    def register():
        fields = {name: request.form.get(name, "") for name in (
            "group", "borrower", "student_id", "phone", "borrowed_on", "due_on", "item_text",
        )}
        item_rows = list(zip(request.form.getlist("item"), request.form.getlist("quantity")))
        try:
            items = [(item, quantity) for item, quantity in item_rows if item]
            if fields["item_text"].strip():
                items.extend(parse_borrow_items(fields["item_text"]))
            loans = store.register(
                group=fields["group"], borrower=fields["borrower"], student_id=fields["student_id"],
                phone=fields["phone"], borrowed_on=fields["borrowed_on"], due_on=fields["due_on"],
                items=items,
            )
        except ValueError as error:
            return borrow_page(fields=fields, item_rows=item_rows, error=str(error), status=400)

        total = sum(loan.quantity for loan in loans)
        flash(f"{loans[0].group}조 대여 등록을 완료했습니다. 총 {total}개", "success")
        return redirect(url_for("records", group=loans[0].group), code=303)

    @app.get("/returns")
    def returns():
        return lookup_page("returns")

    @app.post("/returns")
    def record_returns():
        loan_ids = request.form.getlist("loan_id")
        quantities = request.form.getlist("return_quantity")
        expected = request.form.getlist("expected_returned")
        if not (len(loan_ids) == len(quantities) == len(expected)):
            return lookup_page("returns", error="반납 입력을 다시 확인하세요.", status=400)

        entries = [(loan_id, quantity, count) for loan_id, quantity, count in zip(loan_ids, quantities, expected)
                   if quantity.strip()]
        try:
            updated = store.record_returns(entries)
        except LoanConflict as error:
            return lookup_page("returns", error=str(error), status=409)
        except LookupError as error:
            return lookup_page("returns", error=str(error), status=404)
        except ValueError as error:
            return lookup_page("returns", error=str(error), status=400)

        remaining = sum(loan.remaining for loan in updated)
        flash(f"반납을 처리했습니다. 선택한 물품의 미반납 수량은 {remaining}개입니다.", "success")
        return redirect(url_for("returns", group=request.args.get("group") or None), code=303)

    @app.get("/records")
    def records():
        return lookup_page("records")

    @app.get("/api/loans/outstanding")
    def outstanding():
        try:
            group = positive_int(request.args.get("group"), "조 번호")
        except ValueError as error:
            return jsonify(error=str(error)), 400
        return jsonify(group=group, items=store.outstanding_by_item(group))

    @app.errorhandler(ValueError)
    @app.errorhandler(OSError)
    def data_error(error):
        return render_template("index.html", section="error", error=str(error)), 500

    return app


def main():
    parser = argparse.ArgumentParser(description="CSV 기반 LabMate 대여·반납 사이트")
    parser.add_argument("--port", type=int, default=5003)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("포트 번호는 1~65535 범위여야 합니다.")
    create_app().run(host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()

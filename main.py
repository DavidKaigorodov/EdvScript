import os
import tkinter as tk
from tkinter import filedialog
import dbf


# 1. Константы
HEADER_LABELS = [
    "O1,C,1","O31_4,C,20","O2,C,14","O3,C,3","O4,C,3","O5,C,1","O6,C,40","O7,C,40",
    "O8,C,40","O9,C,1","O10,C,10","O11,C,10","O12,C,40","O13,C,40","O14,C,40","O15,C,40",
    "O16,C,40","O17,N,1,0","O18,C,14","O19,C,80","O20,C,8","O21,N,8,0","O22,C,10","O23,C,80",
    "O24,C,200","O25,C,200","O26,N,1,0","O27,N,3,0","O28,C,100","OO17,C,100","OO18,C,3",
    "OO19,C,100","OO20,C,40","OO21,C,40",
    "L1,C,1","L2,N,3,0","L3,C,80","L4,C,8","L5,C,10","L6,C,10","L7,C,80","L8,C,10","L9,C,10",
    "NOM_L,N,1,0","KODS,C,2"
]

BASE_NAMES = [lbl.split(",")[0].upper() for lbl in HEADER_LABELS]

POSITIONS_O = {
    "O1": (0, 1), "O2": (1, 14), "O3": (15, 3), "O4": (18, 3), "O6": (21, 40),
    "O7": (61, 40), "O8": (101, 40), "O9": (141, 1), "O10": (142, 10),
    "O16": (152, 40), "O17": (192, 1), "O18": (193, 14), "O19": (207, 80),
    "O20": (287, 8), "O21": (295, 8), "O22": (303, 10), "O23": (313, 80),
    "O24": (393, 200), "O26": (593, 1), "O27": (594, 3), "O31_4": (846, 2),
}

POSITIONS_L = {
    "L1": (0, 1), "L2": (1, 3), "L3": (4, 80),
    "L4_PARTS": ((84, 3), (87, 5)),
    "L5": (92, 10), "L6": (112, 10), "L7": (122, 80),
    "L8": (202, 10), "L9": (212, 10),
}

NUMERIC_FIELDS = {name for name, label in zip(BASE_NAMES, HEADER_LABELS) if ",N" in label}



# 2. Функции
def select_file():
    root = tk.Tk()
    root.withdraw()
    file_path = filedialog.askopenfilename(title="Выберите входной файл")
    if not file_path:
        raise SystemExit("Файл не выбран")
    return file_path


def read_file(path):
    with open(path, "r", encoding="cp866", errors="ignore") as f:
        return [line.rstrip("\n") for line in f]


def create_dbf(code, folder):
    result_folder = os.path.join(folder, "result")
    os.makedirs(result_folder, exist_ok=True)
    path = os.path.join(result_folder, f"{code}.dbf")

    if os.path.exists(path):
        table = dbf.Table(path, codepage="cp866")
        table.open(mode=dbf.READ_WRITE)
    else:
        dbf_fields = []
        for lbl in HEADER_LABELS:
            name, ftype = lbl.split(",")[0].upper(), lbl.split(",")[1]
            if ftype == "C":
                size = int(lbl.split(",")[2])
                dbf_fields.append(f"{name} C({size})")
            elif ftype == "N":
                size, dec = int(lbl.split(",")[2]), int(lbl.split(",")[3])
                dbf_fields.append(f"{name} N({size},{dec})")
        table = dbf.Table(path, ";".join(dbf_fields), codepage="cp866")
        table.open(mode=dbf.READ_WRITE)
    return table


def parse_O_line(line):
    data = {}
    for name in BASE_NAMES:
        if name.startswith("L"):
            data[name] = None if name in NUMERIC_FIELDS else ""
            continue
        pos = POSITIONS_O.get(name)
        raw = line[pos[0]:pos[0]+pos[1]] if pos else ""
        if name in NUMERIC_FIELDS:
            digits = "".join(ch for ch in raw if ch.isdigit())
            data[name] = int(digits) if digits else None
        else:
            data[name] = raw.rstrip()
    return data


def parse_L_line(line, base_data):
    record = base_data.copy()
    for name in POSITIONS_L:
        if name == "L4_PARTS":
            parts = POSITIONS_L["L4_PARTS"]
            part1 = line[parts[0][0]:parts[0][0]+parts[0][1]]
            part2 = line[parts[1][0]:parts[1][0]+parts[1][1]]
            record["L4"] = (part1 + part2).rstrip()
            continue
        pos = POSITIONS_L[name]
        raw = line[pos[0]:pos[0]+pos[1]]
        if name in NUMERIC_FIELDS:
            digits = "".join(ch for ch in raw if ch.isdigit())
            record[name] = int(digits) if digits else None
        else:
            max_len = pos[1]
            record[name] = raw[:max_len].rstrip()
    return record



# 3. Основной процесс
def main():
    file_path = select_file()
    raw_lines = read_file(file_path)
    base_folder = os.path.dirname(file_path)
    open_tables = {}
    errors = []  # список ошибок записи

    i = 0
    total_lines = len(raw_lines)

    while i < total_lines:
        line = raw_lines[i]
        if not line:
            i += 1
            continue

        if line[0] in ("О", "O"):
            person_data = parse_O_line(line)
            code_org = person_data.get("O4", "UNKNOWN")
            if code_org not in open_tables:
                open_tables[code_org] = create_dbf(code_org, base_folder)
            table = open_tables[code_org]

            j = i + 1
            has_L = False
            while j < total_lines and raw_lines[j] and raw_lines[j][0] in ("Л", "L"):
                Lline = raw_lines[j]
                record = parse_L_line(Lline, person_data)
                try:
                    table.append(record)
                except Exception as e:
                    errors.append(f"Ошибка записи строки {j+1}: {e}")
                has_L = True
                j += 1

            if not has_L:
                try:
                    table.append(person_data)
                except Exception as e:
                    errors.append(f"Ошибка записи строки {i+1}: {e}")

            i = j
        else:
            i += 1

    for t in open_tables.values():
        t.close()

    print(f"Готово. Создано файлов: {len(open_tables)} в папке {os.path.join(base_folder, 'result')}")
    if errors:
        print("\n⚠ОШИБКИ")
        for err in errors:
            print(err)
    else:
        print("\nОшибок не обнаружено")
if __name__ == "__main__":
    main()

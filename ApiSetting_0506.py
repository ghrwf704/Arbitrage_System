import tkinter as tk
import os
from dotenv import load_dotenv
import tkinter.messagebox as messagebox  

# .env ファイルから環境変数を読み込む（UTF-8エンコーディング指定）
load_dotenv(encoding='utf-8')

# メインウィンドウの作成
root = tk.Tk()
root.title("Arbit5設定アプリ")
root.geometry("600x800")  # 縦長に調整

# 取引所とフィールド名を定義
exchanges = ["BTCBOX", "Bitbank", "GMO", "bitFlyer", "Coincheck"]
fields = ["APIキー", "シークレットキー"]

# 新たに追加するフォームのフィールド
additional_fields = {
    "取引単位 (BTC)": "BTC_AMOUNT",
    "レート確認間隔（秒）": "TIME_INTERVAL",
    "閾値 (利益)": "PROFIT_THRESHOLD",
    "通知受信用メールアドレス": "RECIPIENT_EMAIL"
}

additional_fields_descriptions = {
    "取引単位 (BTC)": "必須 推奨値：0.001",
    "レート確認間隔（秒）": "必須 推奨値：10",
    "閾値 (利益)": "必須 推奨値：0.0004～0.0008",
    "通知受信用メールアドレス": "任意 通知先のアドレス"
}

entry_boxes = {}

# フレームの作成（フォーム配置用）
frame_left = tk.Frame(root)
frame_left.pack(padx=10, pady=10, anchor="n")

# 「テキストボックスをクリック後にCTRL + Vでクリップボードから貼り付けができます」ラベルを最上部に追加
instruction_label = tk.Label(frame_left, text="テキストボックスをクリック後にCTRL + Vでクリップボードから貼り付けができます", fg="gray")
instruction_label.grid(row=0, columnspan=2, pady=(10, 5))

# 「取引単位 (BTC)」から「再起動する」までを配置
row = 1  # 説明文の下に配置
for field_label, env_var in additional_fields.items():
    label = tk.Label(frame_left, text=field_label)
    label.grid(row=row, column=0, sticky="w", padx=10, pady=(0, 5))

    entry = tk.Entry(frame_left, width=40)
    entry.grid(row=row, column=1, padx=10, pady=(0, 5))

    entry_boxes[env_var] = entry

    field_value = os.getenv(env_var)
    if field_value:  # 空の場合は何も挿入しない
        entry.insert(0, field_value)

    # 説明文を追加
    description = tk.Label(frame_left, text=additional_fields_descriptions[field_label], fg="gray", anchor="w")
    description.grid(row=row, column=2, padx=10, pady=(0, 5), sticky="w")

    row += 1

# 「23:50にPCを再起動する」チェックボックスの追加
restart_at_2350_var = tk.BooleanVar()
restart_checkbox = tk.Checkbutton(
    frame_left, 
    text="23:50にPCを再起動する",
    variable=restart_at_2350_var
)
restart_checkbox.grid(row=row, columnspan=2, pady=(20, 10))
row += 1

# 2行に分けて説明ラベルを追加
info_label_line1 = tk.Label(frame_left, text="使用する取引所はAPIキーとシークレットキー両方設定（使用しない場合空欄）", fg="gray", anchor="w")
info_label_line1.grid(row=row, columnspan=2, pady=(5, 0), sticky="w")
info_label_line2 = tk.Label(frame_left, text="", fg="gray", anchor="w")
info_label_line2.grid(row=row + 1, columnspan=2, pady=(0, 20), sticky="w")
row += 2

# .envファイルからチェックボックスの初期状態を設定
restart_env_value = os.getenv("RESTART_AT_2350", "False")
restart_at_2350_var.set(restart_env_value.lower() == "true")  # "true"の場合にチェック

# 取引所用の入力ボックス
for exchange in exchanges:
    exchange_label = tk.Label(frame_left, text=f"{exchange}の設定", font=("Arial", 12, "bold"))
    exchange_label.grid(row=row, columnspan=2, pady=(10, 0))
    row += 1

    entry_boxes[exchange] = {}
    for field in fields:
        field_label = tk.Label(frame_left, text=field)
        field_label.grid(row=row, column=0, sticky="w", padx=10, pady=(0, 5))

        entry = tk.Entry(frame_left, width=40)
        entry.grid(row=row, column=1, padx=10, pady=(0, 5))

        entry_boxes[exchange][field] = entry

        if field == "APIキー":
            key = os.getenv(f"{exchange}_API_KEY")
            if key:  # 空の場合は何も挿入しない
                entry.insert(0, key)
        elif field == "シークレットキー":
            secret = os.getenv(f"{exchange}_SECRET")
            if secret:  # 空の場合は何も挿入しない
                entry.insert(0, secret)

        row += 1

# 保存ボタン
def save_data():
    try:
        # .env ファイルのパス
        env_file_path = ".env"

        # 現在の .env ファイルの内容を取得
        current_env = {}
        if os.path.exists(env_file_path):
            with open(env_file_path, "r", encoding="utf-8") as f:
                for line in f:
                    if "=" in line:
                        key, value = line.strip().split("=", 1)
                        current_env[key] = value

        # 新しい値で更新
        for exchange in exchanges:
            api_key = entry_boxes[exchange]["APIキー"].get()
            secret_key = entry_boxes[exchange]["シークレットキー"].get()

            # 空白を許容し、空の場合は空文字を保存
            current_env[f"{exchange}_API_KEY"] = api_key.strip()
            current_env[f"{exchange}_SECRET"] = secret_key.strip()

        for field_label, env_var in additional_fields.items():
            field_value = entry_boxes[env_var].get()
            # 空白を許容し、空の場合は空文字を保存
            current_env[env_var] = field_value.strip()

        # チェックボックスの状態を保存
        restart_state = "True" if restart_at_2350_var.get() else "False"
        current_env["RESTART_AT_2350"] = restart_state

        # .env ファイルに書き込み
        with open(env_file_path, "w", encoding="utf-8") as f:
            for key, value in current_env.items():
                f.write(f"{key}={value}\n")

        print("APIキーと設定が .env に保存されました。")
        messagebox.showinfo("保存完了", ".envファイルに設定を保存しました。")
    except Exception as e:
        print(f"データ保存中にエラーが発生しました: {e}")

save_button = tk.Button(frame_left, text="APIキーと設定を保存", command=save_data)
save_button.grid(row=row, columnspan=2, pady=(20, 10))
row += 1

# 保存後の説明ラベル
after_save_label = tk.Label(
    frame_left, 
    text="設定完了後に arbit5.exe を起動すると license.txt が生成されるので代理店まで送付ください。",
    fg="blue",
    anchor="w"
)
after_save_label.grid(row=row, columnspan=2, pady=(10, 20), sticky="w")

# メインループ開始
root.mainloop()

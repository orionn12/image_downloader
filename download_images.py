import os
import sys
import logging
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from icrawler.builtin import BingImageCrawler, BingFeeder

# Bingの検索クエリをカスタマイズするためのFeederクラス
class CustomBingFeeder(BingFeeder):
    def feed(self, keyword, offset, max_num, filters=None):
        # セーフサーチを強制的にOFFにするための全URLパラメータを追加
        base_url = "https://www.bing.com/images/async?q={}&first={}&adlt=off&adlt_set=off&safeSearch=off"
        self.filter = self.get_filter()
        filter_str = self.filter.apply(filters)
        filter_str = "&qft=" + filter_str if filter_str else ""

        for i in range(offset, offset + max_num, 20):
            url = base_url.format(keyword, i) + filter_str
            self.out_queue.put(url)
            self.logger.debug(f"put url to url_queue: {url}")

# カスタムFeederを使用するCrawlerクラス
class CustomBingImageCrawler(BingImageCrawler):
    def __init__(self, *args, **kwargs):
        super().__init__(feeder_cls=CustomBingFeeder, *args, **kwargs)
        # 確実にCookieを読ませるため、User-Agentを一般的なブラウザに偽装する
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept-Language': 'ja,en-US;q=0.9,en;q=0.8',
        })
        # セーフサーチを確実にOFFにするための関連Cookieをすべて設定
        self.session.cookies.set('SRCHHPGUSR', 'ADLT=OFF', domain='.bing.com')
        self.session.cookies.set('adlt', 'off', domain='.bing.com')
        self.session.cookies.set('adlt_set', 'off', domain='.bing.com')
        self.session.cookies.set('AdultReq', 'off', domain='.bing.com')

def download_images(keyword, max_num):
    print(f"=== 画像ダウンローダー (Powered by Bing) ===")
    print(f"「{keyword}」の画像を最大 {max_num} 枚ダウンロードします... (セーフサーチ: OFF)\n")
    
    # 実行ファイルまたはスクリプトのあるディレクトリを取得
    if getattr(sys, 'frozen', False):
        # EXEとして実行されている場合
        base_dir = os.path.dirname(sys.executable)
    else:
        # 通常のスクリプトとして実行されている場合
        base_dir = os.path.dirname(os.path.abspath(__file__))
        
    save_dir = os.path.join(base_dir, 'downloads', keyword.replace(' ', '_'))
    os.makedirs(save_dir, exist_ok=True)
    
    # 既存のロガーの出力を抑制してコンソールを綺麗に保つ
    logging.getLogger('icrawler').setLevel(logging.WARNING)

    print("画像URLを取得し、ダウンロードを開始しています...")
    try:
        # カスタムCrawlerを使用してBingから画像を収集・保存
        bing_crawler = CustomBingImageCrawler(storage={'root_dir': save_dir})
        bing_crawler.crawl(keyword=keyword, max_num=max_num)
        
        # 保存されたファイル数をカウント
        downloaded_count = len([name for name in os.listdir(save_dir) if os.path.isfile(os.path.join(save_dir, name))])
        
        print(f"\nダウンロードが完了しました！（成功: {downloaded_count}枚）")
        print(f"保存先: {save_dir}")
        if downloaded_count == 0:
            print("画像を1枚も取得できませんでした。時間をおいて再試行してください。")
            
        return downloaded_count
            
    except Exception as e:
        print(f"\nエラーが発生しました: {e}")
        return 0

def start_gui():
    """Tkinter UI を表示して実行する"""
    root = tk.Tk()
    root.title("Bing画像ダウンローダー")
    root.geometry("400x250")
    
    # メインフレーム
    frame = ttk.Frame(root, padding="20")
    frame.pack(fill=tk.BOTH, expand=True)
    
    # キーワード
    ttk.Label(frame, text="検索キーワード:").grid(row=0, column=0, sticky=tk.W, pady=5)
    keyword_entry = ttk.Entry(frame, width=30)
    keyword_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=5)
    keyword_entry.focus()
    
    # ダウンロード数
    ttk.Label(frame, text="ダウンロード数:").grid(row=1, column=0, sticky=tk.W, pady=5)
    num_entry = ttk.Entry(frame, width=10)
    num_entry.insert(0, "10") # デフォルト10
    num_entry.grid(row=1, column=1, sticky=tk.W, pady=5)

    # ステータス表示
    status_label = ttk.Label(frame, text="キーワードを入力して開始してください", foreground="gray")
    status_label.grid(row=3, column=0, columnspan=2, pady=10)
    
    def on_click():
        keyword = keyword_entry.get().strip()
        num_str = num_entry.get().strip()
        
        if not keyword:
            messagebox.showwarning("エラー", "キーワードを入力してください。")
            return
            
        try:
            max_num = int(num_str) if num_str else 10
        except ValueError:
            messagebox.showerror("エラー", "枚数は数値で入力してください。")
            return
            
        # 実行ボタンと入力を無効化
        start_button.state(['disabled'])
        keyword_entry.state(['disabled'])
        num_entry.state(['disabled'])
        status_label.config(text=f"「{keyword}」をダウンロード中...", foreground="blue")
        
        # 別スレッドで実行
        def run_proc():
            count = download_images(keyword, max_num)
            root.after(0, lambda: finalize(count))
            
        def finalize(count):
            status_label.config(text="完了しました！", foreground="green")
            start_button.state(['!disabled'])
            keyword_entry.state(['!disabled'])
            num_entry.state(['!disabled'])
            messagebox.showinfo("完了", f"{count}枚のダウンロードが完了しました。")
            
        threading.Thread(target=run_proc, daemon=True).start()

    # 開始ボタン
    start_button = ttk.Button(frame, text="ダウンロード開始", command=on_click)
    start_button.grid(row=4, column=0, columnspan=2, pady=10)
    
    # エンターキー対応
    root.bind('<Return>', lambda e: on_click())
    
    root.mainloop()

def main():
    if len(sys.argv) > 1:
        # コマンドライン引数がある場合はCLIとして動作
        args = sys.argv[1:]
        # --safe-off は不要になったが互換性のために読み飛ばす
        if "--safe-off" in args:
            args.remove("--safe-off")
            
        keyword = args[0] if len(args) > 0 else ""
        max_num = int(args[1]) if len(args) > 1 else 10
        
        if not keyword:
            print("エラー: キーワードを指定してください。")
            return
            
        download_images(keyword, max_num)
    else:
        # 引数がない場合はGUIを起動
        start_gui()

if __name__ == '__main__':
    main()

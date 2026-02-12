"""
WSGI エントリーポイント（本番デプロイ用）
Render.com / Gunicorn から使用
"""
import sys
import os

# プロジェクトルートをパスに追加
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from web.app import app

if __name__ == "__main__":
    app.run()

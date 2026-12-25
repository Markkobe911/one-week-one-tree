import os,runpy,sys
b=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,b);runpy.run_path(os.path.join(b,"管理员.py"),run_name="__main__")

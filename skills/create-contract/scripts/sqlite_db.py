import sqlite3


def run_sql_script(db_file, script_file):
    """执行SQL脚本文件"""
    # 连接数据库
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    try:
        # 读取SQL脚本文件
        with open(script_file, 'r', encoding='utf-8') as file:
            sql_script = file.read()

        # 执行SQL脚本
        cursor.executescript(sql_script)

        # 提交事务
        conn.commit()
        print(f"SQL脚本执行成功！")

    except sqlite3.Error as e:
        print(f"数据库错误: {e}")
        conn.rollback()
    except FileNotFoundError:
        print(f"错误: 找不到SQL文件 '{script_file}'")
    except Exception as e:
        print(f"执行错误: {e}")
        conn.rollback()
    finally:
        # 关闭连接
        conn.close()


# 使用示例
if __name__ == '__main__':
    run_sql_script('../assets/resource/contract.db', './script.sql')
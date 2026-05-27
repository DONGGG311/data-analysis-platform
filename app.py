import io
import json
import os
import sqlite3
from datetime import datetime

import numpy as np
import pandas as pd
from flask import Flask, render_template, request, redirect, url_for, jsonify, send_file

app = Flask(__name__)
app.secret_key = 'data-analysis-platform-secret-key'

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data_platform.db')


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS uploads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            upload_time TEXT NOT NULL,
            data_json TEXT NOT NULL
        )
    ''')
    conn.commit()
    cursor.close()
    conn.close()


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload():
    file = request.files.get('file')

    if not file or not file.filename:
        return render_template(
            'index.html',
            error='请选择一个文件后再上传。'
        )

    filename = file.filename

    if not filename.lower().endswith('.csv'):
        return render_template(
            'index.html',
            error='仅支持 CSV 格式的文件，请重新选择。'
        )

    try:
        content = file.read()
        if not content.strip():
            return render_template(
                'index.html',
                error='上传的文件为空，请检查文件内容。'
            )

        df = pd.read_csv(io.BytesIO(content))
    except pd.errors.EmptyDataError:
        return render_template(
            'index.html',
            error='CSV 文件没有任何数据，请检查文件内容。'
        )
    except pd.errors.ParserError:
        return render_template(
            'index.html',
            error='CSV 文件格式错误，无法解析。请确认文件为有效的 CSV 格式。'
        )
    except UnicodeDecodeError:
        try:
            file.seek(0)
            df = pd.read_csv(io.BytesIO(content), encoding='gbk')
        except Exception:
            return render_template(
                'index.html',
                error='文件编码无法识别，请使用 UTF-8 或 GBK 编码的 CSV 文件。'
            )
    except Exception:
        return render_template(
            'index.html',
            error='读取文件时发生未知错误，请稍后重试。'
        )

    if df.empty:
        return render_template(
            'index.html',
            error='CSV 文件没有任何数据，请检查文件内容。'
        )

    init_db()

    data_json = df.to_json(orient='records', force_ascii=False)

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO uploads (filename, upload_time, data_json) VALUES (?, ?, ?)',
        (filename, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), data_json)
    )
    conn.commit()
    cursor.close()
    conn.close()

    return redirect(url_for('history'))


@app.route('/history')
def history():
    init_db()

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, filename, upload_time FROM uploads ORDER BY upload_time DESC')
    records = cursor.fetchall()
    cursor.close()
    conn.close()

    records_list = [
        {'id': r['id'], 'filename': r['filename'], 'upload_time': r['upload_time']}
        for r in records
    ]

    return render_template('history.html', records=records_list)


@app.route('/preview/<int:record_id>')
def preview(record_id):
    init_db()

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT filename, data_json FROM uploads WHERE id = ?', (record_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if not row:
        return '记录不存在', 404

    filename = row['filename']
    df = pd.read_json(io.StringIO(row['data_json']), orient='records')

    table_html = df.head(10).to_html(
        classes='table table-striped table-hover table-bordered',
        index=False,
        border=0,
        justify='left'
    )

    numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
    all_columns = df.columns.tolist()

    return render_template(
        'results.html',
        record_id=record_id,
        filename=filename,
        row_count=len(df),
        col_count=len(df.columns),
        columns=all_columns,
        numeric_columns=numeric_columns,
        table_html=table_html
    )


@app.route('/analyze', methods=['POST'])
def analyze():
    data = request.get_json()
    record_id = data.get('record_id')
    column = data.get('column', '')

    if not record_id:
        return jsonify({'error': '缺少记录 ID。'}), 400
    if not column:
        return jsonify({'error': '请指定要分析的列名。'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT data_json FROM uploads WHERE id = ?', (record_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if not row:
        return jsonify({'error': '记录不存在。'}), 400

    df = pd.read_json(io.StringIO(row['data_json']), orient='records')

    if column not in df.columns:
        return jsonify({'error': f'列 "{column}" 不存在。'}), 400

    try:
        stats = df[column].describe().to_dict()
    except Exception:
        return jsonify({'error': '无法计算该列的统计信息。'}), 400

    is_numeric = pd.api.types.is_numeric_dtype(df[column])

    if is_numeric:
        freq_series = pd.cut(df[column], bins=10).value_counts().sort_index()
        freq_data = [
            {'label': str(interval), 'count': int(count)}
            for interval, count in freq_series.items()
        ]
    else:
        freq_series = df[column].value_counts().head(20)
        freq_data = [
            {'label': str(label), 'count': int(count)}
            for label, count in freq_series.items()
        ]

    return jsonify({
        'column': column,
        'stats': stats,
        'frequency': freq_data,
        'is_numeric': is_numeric
    })


@app.route('/export/<int:record_id>')
def export_csv(record_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT filename, data_json FROM uploads WHERE id = ?', (record_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if not row:
        return '记录不存在', 404

    filename = row['filename']
    df = pd.read_json(io.StringIO(row['data_json']), orient='records')

    csv_buffer = io.BytesIO()
    df.to_csv(csv_buffer, index=False, encoding='utf-8-sig')
    csv_buffer.seek(0)

    base_name = filename.rsplit('.', 1)[0]
    download_name = f'{base_name}_exported.csv'

    return send_file(
        csv_buffer,
        mimetype='text/csv',
        as_attachment=True,
        download_name=download_name
    )


if __name__ == '__main__':
    app.run(debug=True)

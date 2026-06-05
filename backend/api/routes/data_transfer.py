"""数据导出/导入 API — .novelforge 格式（本质是 ZIP）。"""

import json
import os
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from data.storage_config import get_storage_root

router = APIRouter(prefix="/api/data", tags=["data_transfer"])


@router.get("/export")
async def export_all_data(background_tasks: BackgroundTasks):
    """导出全部工作区为 .novelforge 文件。"""
    storage_root = get_storage_root()
    if not storage_root.exists():
        raise HTTPException(404, "没有可导出的数据")

    files = []
    for ws in storage_root.iterdir():
        if not ws.is_dir() or ws.name.startswith('.'):
            continue
        for f in ws.rglob('*.json'):
            files.append((f, str(f.relative_to(storage_root))))

    if not files:
        raise HTTPException(404, "没有可导出的数据")

    tmp = tempfile.NamedTemporaryFile(suffix='.novelforge', delete=False)
    with zipfile.ZipFile(tmp.name, 'w', zipfile.ZIP_DEFLATED) as zf:
        meta = {
            'version': '1.0',
            'exported_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'file_count': len(files),
        }
        zf.writestr('__metadata__.json', json.dumps(meta, ensure_ascii=False, indent=2))
        for path, arc in files:
            zf.write(path, arc)

    # 响应发送后自动清理临时文件
    background_tasks.add_task(os.unlink, tmp.name)

    ts = time.strftime('%Y%m%d_%H%M%S')
    return FileResponse(tmp.name, filename=f"NovelForge_备份_{ts}.novelforge")


@router.post("/import")
async def import_data(file: UploadFile = File(...)):
    """从 .novelforge 文件导入数据。"""
    if not file.filename or not file.filename.endswith('.novelforge'):
        raise HTTPException(400, "请上传 .novelforge 格式的文件")

    storage_root = get_storage_root()
    storage_root.mkdir(parents=True, exist_ok=True)
    tmp_dir = tempfile.mkdtemp()
    tmp_file = Path(tmp_dir) / 'upload.novelforge'

    try:
        with open(tmp_file, 'wb') as f:
            f.write(await file.read())

        imported = 0
        with zipfile.ZipFile(tmp_file, 'r') as zf:
            for info in zf.infolist():
                if info.filename == '__metadata__.json' or info.filename.endswith('/'):
                    continue
                target = storage_root / info.filename
                # 安全检查：防止路径遍历
                try:
                    target.resolve().relative_to(storage_root.resolve())
                except ValueError:
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with open(target, 'wb') as f:
                    f.write(zf.read(info.filename))
                imported += 1

        return {'ok': True, 'imported': imported}
    except zipfile.BadZipFile:
        raise HTTPException(400, "文件格式错误")
    except Exception as e:
        raise HTTPException(500, f"导入失败: {e}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.get("/stats")
async def get_data_stats():
    """获取数据统计。"""
    root = get_storage_root()
    if not root.exists():
        return {'workspaces': 0, 'total_files': 0, 'total_size_mb': 0}

    ws_count = file_count = total_size = 0
    for ws in root.iterdir():
        if not ws.is_dir() or ws.name.startswith('.'):
            continue
        ws_count += 1
        for f in ws.rglob('*'):
            if f.is_file():
                file_count += 1
                total_size += f.stat().st_size

    return {
        'workspaces': ws_count,
        'total_files': file_count,
        'total_size_mb': round(total_size / 1048576, 2),
    }

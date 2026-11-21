"""Owned local decoder child. No Qt, user profile, network, or model runtime."""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import struct
import sys


# -I omits the repository from sys.path. Admit only this known code parent.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class _BasicLimits(C.Structure):
    _fields_ = [("process_time", C.c_longlong), ("job_time", C.c_longlong),
        ("flags", W.DWORD), ("min_working", C.c_size_t),
        ("max_working", C.c_size_t), ("active_limit", W.DWORD),
        ("affinity", C.c_size_t), ("priority", W.DWORD),
        ("scheduling", W.DWORD)]


class _ExtendedLimits(C.Structure):
    _fields_ = [("basic", _BasicLimits), ("io", C.c_ulonglong * 6),
        ("process_memory", C.c_size_t), ("job_memory", C.c_size_t),
        ("peak_process", C.c_size_t), ("peak_job", C.c_size_t)]


def _bound_memory(maximum: int):
    """Bound native decoder, frames and Python together before loading PyAV."""
    if os.name != "nt":
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (maximum, maximum))
        return None
    kernel = C.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [W.LPVOID, W.LPCWSTR]
    kernel.CreateJobObjectW.restype = W.HANDLE
    kernel.SetInformationJobObject.argtypes = [W.HANDLE, C.c_int, W.LPVOID, W.DWORD]
    kernel.SetInformationJobObject.restype = W.BOOL
    kernel.GetCurrentProcess.restype = W.HANDLE
    kernel.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
    kernel.AssignProcessToJobObject.restype = W.BOOL
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise C.WinError(C.get_last_error())
    limits = _ExtendedLimits()
    limits.basic.flags = 0x100 | 0x2000  # process memory; kill on job close
    limits.process_memory = maximum
    if not kernel.SetInformationJobObject(job, 9, C.byref(limits), C.sizeof(limits)):
        raise C.WinError(C.get_last_error())
    if not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
        raise C.WinError(C.get_last_error())
    return job  # Keep handle live until process exit.


def _send(message: dict, rgb: bytes = b"") -> None:
    header = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("!I", len(header)))
    sys.stdout.buffer.write(header)
    if rgb:
        sys.stdout.buffer.write(rgb)
    sys.stdout.buffer.flush()


def main() -> int:
    try:
        raw = sys.stdin.buffer.readline(16 * 1024 * 1024 + 1)
        if not raw.endswith(b"\n") or len(raw) > 16 * 1024 * 1024:
            raise ValueError("Decoder request exceeds its bound.")
        request = json.loads(raw)
        # Keep aggregate PyAV allocations and RGB copies below this owned cap.
        memory_job = _bound_memory(768 * 1024 * 1024)
        from core.video_decoder import iter_video_preview_frames, verify_video_output
        from core.video_generation import VideoGenerationRequest, VideoSourceAsset
        import av
        common = dict(allowed_root=request["allowed_root"], av_module=av,
            max_bytes=request["max_bytes"], max_frame_bytes=request["max_frame_bytes"],
            max_seconds=request["max_seconds"])
        if request["operation"] == "verify":
            expected = VideoGenerationRequest.from_dict(request["expected_request"])
            result = verify_video_output(request["path"], expected,
                privacy_disposition=request["privacy_disposition"], **common)
            _send({"kind": "result", "asset": result.asset.to_dict(),
                "decoder_evidence": result.decoder_evidence})
        elif request["operation"] == "preview":
            asset = VideoSourceAsset.from_dict(request["asset"])
            for frame in iter_video_preview_frames(request["path"], asset,
                    start_pts=request["start_pts"], **common):
                _send({"kind": "frame", "pts": frame.pts, "width": frame.width,
                    "height": frame.height, "rgb_length": len(frame.rgb)}, frame.rgb)
        else:
            raise ValueError("Unknown decoder operation.")
        _send({"kind": "end"})
        del memory_job
        return 0
    except BaseException as exc:
        try:
            _send({"kind": "error", "message": str(exc)[:2000]})
        except OSError:
            pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

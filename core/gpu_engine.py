"""
Rule_Endogeny · GPU Acceleration Interface
Zero-intrusion optional plugin: auto-detect GPU backends,
graceful CPU fallback when none available.
"""

# ═══════════════════════════════════════════════════════════
# DEPRECATED - v1 module. No longer imported or used.
# System now driven by SelfReferenceEngine (v3):
#   SymbolSpace - Surprise - Topology-conditioned Operators
# Keep for reference only. Do not modify.
# ═══════════════════════════════════════════════════════════

import numpy as np
from typing import Optional


class GPUEngine:
    """
    GPU acceleration engine — optional capability plugin.
    Auto-detects cupy / numba.cuda / torch.cuda; falls back to CPU mode.
    All interfaces are unified; callers need not care about the backend.
    """

    def __init__(self):
        self._backend: str = "cpu"
        self._xp = np
        self._torch = None
        self._device_info: dict = {}
        self._detect_backend()

    def _detect_backend(self):
        """Auto-detect available GPU backends by priority."""
        try:
            import cupy as cp
            _ = cp.array([1.0])
            self._xp = cp
            self._backend = "cupy"
            self._device_info = self._cupy_device_info(cp)
            return
        except Exception:
            pass

        try:
            from numba import cuda
            if cuda.is_available():
                self._xp = np
                self._backend = "numba"
                self._device_info = self._numba_device_info(cuda)
                return
        except Exception:
            pass

        try:
            import torch
            if torch.cuda.is_available():
                self._xp = np
                self._torch = torch
                self._backend = "torch"
                self._device_info = self._torch_device_info(torch)
                return
        except Exception:
            pass

        self._xp = np
        self._backend = "cpu"
        self._device_info = {"mode": "CPU only", "cpu_cores": self._cpu_core_count()}

    def _cupy_device_info(self, cp) -> dict:
        try:
            dev = cp.cuda.Device()
            props = cp.cuda.runtime.getDeviceProperties(dev.id) if hasattr(cp.cuda.runtime, 'getDeviceProperties') else {}
            return {
                "backend": "cupy",
                "device_name": getattr(props, 'name', b'unknown').decode() if isinstance(getattr(props, 'name', b''), bytes) else str(getattr(props, 'name', 'unknown')),
                "device_id": dev.id,
                "total_memory_mb": round(getattr(props, 'totalGlobalMem', 0) / (1024 * 1024), 1) if hasattr(props, 'totalGlobalMem') else 0,
                "compute_capability": f"{getattr(props, 'major', '?')}.{getattr(props, 'minor', '?')}" if hasattr(props, 'major') else "N/A",
            }
        except Exception:
            return {"backend": "cupy", "error": "device query failed"}

    def _numba_device_info(self, cuda) -> dict:
        try:
            dev = cuda.get_current_device()
            return {
                "backend": "numba.cuda",
                "device_name": getattr(dev, 'name', b'unknown').decode() if isinstance(getattr(dev, 'name', b''), bytes) else str(getattr(dev, 'name', 'unknown')),
                "device_id": dev.id,
                "compute_capability": f"{getattr(dev, 'compute_capability', ('?','?'))[0]}.{getattr(dev, 'compute_capability', ('?','?'))[1]}",
            }
        except Exception:
            return {"backend": "numba.cuda", "error": "device query failed"}

    def _torch_device_info(self, torch) -> dict:
        try:
            name = torch.cuda.get_device_name(0)
            mem = torch.cuda.get_device_properties(0).total_memory
            return {
                "backend": "torch.cuda",
                "device_name": name,
                "device_id": 0,
                "total_memory_mb": round(mem / (1024 * 1024), 1),
                "device_count": torch.cuda.device_count(),
            }
        except Exception:
            return {"backend": "torch.cuda", "error": "device query failed"}

    def _cpu_core_count(self) -> int:
        try:
            import os
            return os.cpu_count() or 1
        except Exception:
            return 1

    def is_available(self) -> bool:
        return self._backend != "cpu"

    def backend_name(self) -> str:
        return self._backend

    def device_info(self) -> dict:
        return dict(self._device_info)

    def matmul(self, a, b):
        """Matrix multiplication (M,K) × (K,N) → (M,N)"""
        a = self._ensure_array(a, dtype=np.float32)
        b = self._ensure_array(b, dtype=np.float32)
        if self._backend == "cupy":
            return self._xp.asnumpy(self._xp.dot(a, b))
        elif self._backend == "torch":
            ta = self._torch.from_numpy(np.asarray(a, dtype=np.float32)).cuda()
            tb = self._torch.from_numpy(np.asarray(b, dtype=np.float32)).cuda()
            return self._torch.mm(ta, tb).cpu().numpy()
        else:
            return np.dot(a, b)

    def cosine_similarity(self, a, b) -> float:
        """Cosine similarity between two 1D vectors"""
        a = self._ensure_array(a, dtype=np.float64).ravel()
        b = self._ensure_array(b, dtype=np.float64).ravel()
        if self._backend == "cupy":
            dot = float(self._xp.dot(a, b))
            na = float(self._xp.linalg.norm(a))
            nb = float(self._xp.linalg.norm(b))
        elif self._backend == "torch":
            ta = self._torch.from_numpy(np.asarray(a, dtype=np.float64)).cuda()
            tb = self._torch.from_numpy(np.asarray(b, dtype=np.float64)).cuda()
            dot = float(self._torch.dot(ta, tb).cpu())
            na = float(self._torch.norm(ta).cpu())
            nb = float(self._torch.norm(tb).cpu())
        else:
            dot = float(np.dot(a, b))
            na = float(np.linalg.norm(a))
            nb = float(np.linalg.norm(b))
        denom = na * nb
        return round(float(dot / denom), 6) if denom > 1e-12 else 0.0

    def batch_cosine(self, matrix, vector):
        """Batch cosine: matrix (N,D) vs vector (D,) → (N,)"""
        matrix = self._ensure_array(matrix, dtype=np.float64)
        vector = self._ensure_array(vector, dtype=np.float64).ravel()
        if self._backend == "cupy":
            m_norm = self._xp.linalg.norm(matrix, axis=1)
            v_norm = self._xp.linalg.norm(vector)
            dot = self._xp.dot(matrix, vector)
            denom = m_norm * v_norm
            result = self._xp.where(denom > 1e-12, dot / denom, 0.0)
            return self._xp.asnumpy(result)
        elif self._backend == "torch":
            tm = self._torch.from_numpy(np.asarray(matrix, dtype=np.float64)).cuda()
            tv = self._torch.from_numpy(np.asarray(vector, dtype=np.float64)).cuda()
            m_norm = self._torch.norm(tm, dim=1)
            v_norm = self._torch.norm(tv)
            dot = self._torch.mv(tm, tv)
            denom = m_norm * v_norm
            result = self._torch.where(denom > 1e-12, dot / denom, self._torch.tensor(0.0, device=tm.device, dtype=self._torch.float64))
            return result.cpu().numpy()
        else:
            m_norm = np.linalg.norm(matrix, axis=1)
            v_norm = np.linalg.norm(vector)
            dot = np.dot(matrix, vector)
            denom = m_norm * v_norm
            result = np.where(denom > 1e-12, dot / denom, 0.0)
            return result

    def normalize(self, data, axis=0):
        """Z-score normalization"""
        data = self._ensure_array(data, dtype=np.float64)
        if self._backend == "cupy":
            mean = self._xp.mean(data, axis=axis, keepdims=True)
            std = self._xp.std(data, axis=axis, keepdims=True)
            std = self._xp.where(std < 1e-12, 1.0, std)
            return self._xp.asnumpy((data - mean) / std)
        elif self._backend == "torch":
            td = self._torch.from_numpy(np.asarray(data, dtype=np.float64)).cuda()
            mean = self._torch.mean(td, dim=axis, keepdim=True)
            std = self._torch.std(td, dim=axis, keepdim=True, unbiased=False)
            std = self._torch.where(std < 1e-12, self._torch.tensor(1.0, device=td.device, dtype=self._torch.float64), std)
            return ((td - mean) / std).cpu().numpy()
        else:
            mean = np.mean(data, axis=axis, keepdims=True)
            std = np.std(data, axis=axis, keepdims=True)
            std = np.where(std < 1e-12, 1.0, std)
            return (data - mean) / std

    def correlation_matrix(self, data):
        """Pearson correlation matrix. data: (N, D) → (D, D)"""
        data = self._ensure_array(data, dtype=np.float64)
        if self._backend == "cupy":
            centered = data - self._xp.mean(data, axis=0, keepdims=True)
            cov = self._xp.dot(centered.T, centered) / (data.shape[0] - 1)
            diag = self._xp.sqrt(self._xp.diag(cov))
            denom = self._xp.outer(diag, diag)
            denom = self._xp.where(denom < 1e-12, 1.0, denom)
            return self._xp.asnumpy(cov / denom)
        elif self._backend == "torch":
            td = self._torch.from_numpy(np.asarray(data, dtype=np.float64)).cuda()
            centered = td - self._torch.mean(td, dim=0, keepdim=True)
            cov = self._torch.mm(centered.T, centered) / (td.shape[0] - 1)
            diag = self._torch.sqrt(self._torch.diag(cov))
            denom = self._torch.ger(diag, diag)
            denom = self._torch.where(denom < 1e-12, self._torch.tensor(1.0, device=td.device, dtype=self._torch.float64), denom)
            return (cov / denom).cpu().numpy()
        else:
            centered = data - np.mean(data, axis=0, keepdims=True)
            cov = np.dot(centered.T, centered) / (data.shape[0] - 1)
            diag = np.sqrt(np.diag(cov))
            denom = np.outer(diag, diag)
            denom = np.where(denom < 1e-12, 1.0, denom)
            return cov / denom

    def _ensure_array(self, data, dtype=np.float64):
        if self._backend == "cupy":
            if isinstance(data, self._xp.ndarray):
                return data.astype(dtype)
            return self._xp.array(data, dtype=dtype)
        else:
            return np.asarray(data, dtype=dtype)

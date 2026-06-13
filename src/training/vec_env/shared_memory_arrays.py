import numpy as np
from multiprocessing.shared_memory import SharedMemory
from typing import Tuple

class SharedNumpyArray:
    def __init__(self, shape: Tuple[int, ...], dtype: np.dtype = np.float32, name: str = None):
        self.shape = shape
        self.dtype = np.dtype(dtype)
        self.nbytes = int(np.prod(shape)) * self.dtype.itemsize
        if name is None:
            self._shm = SharedMemory(create=True, size=self.nbytes)
            self._owner = True
        else:
            self._shm = SharedMemory(name=name, create=False)
            self._owner = False
        self.array = np.ndarray(self.shape, dtype=self.dtype, buffer=self._shm.buf)
        if self._owner:
            self.array[:] = 0

    @property
    def name(self) -> str:
        return self._shm.name

    def close(self):
        self.array = None
        self._shm.close()
        if self._owner:
            try: self._shm.unlink()
            except: pass

    def __del__(self):
        try: self.close()
        except: pass

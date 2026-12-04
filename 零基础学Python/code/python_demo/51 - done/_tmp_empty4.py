import sys
import numpy as np

sys.stdout.reconfigure(encoding='utf-8')

print('--- 1) 直接 empty ---')
print(np.empty((2, 3, 2)))

print('\n--- 2) 先 ones((2,3,2))、释放、再 empty ---')
x = np.ones((2, 3, 2))
del x
print(np.empty((2, 3, 2)))

print('\n--- 3) 先 full(...,7)、释放、再 empty ---')
y = np.full((2, 3, 2), 7.0)
del y
print(np.empty((2, 3, 2)))

print('\n--- 4) 混合：先 zeros 再 ones 再 empty ---')
np.zeros((2, 3, 2))
np.ones((2, 3, 2))
print(np.empty((2, 3, 2)))

print('\n--- 5) 同一块内存反复用：empty 之后清零再 empty ---')
a = np.empty((2, 3, 2))
a[:] = 0
del a
print(np.empty((2, 3, 2)))

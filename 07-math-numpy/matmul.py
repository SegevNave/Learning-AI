import numpy as np
import time

def matmul_numpy(A, B):
  return (A @ B)

def matmul_loops(A, B):
  cols = len(A[0]) # num of cols equals num of nums in each row of A
  rows = len(B) # num of rows equals num of rows in B
  if cols != rows:
      raise ValueError("number of rows in B needs to be equal to number of columns in A")
  inner = cols # could be rows too
  C = [([0]*len(B[0])) for _ in range(len(A))] # creating list C in sized num of rows in A times num of columns in B

  for i in range(len(A)):
    for j in range(len(B[0])):
      for k in range(inner):
        C[i][j] += B[k][j]*A[i][k]
  return C


array1 = np.random.rand(50,50)
array2 = np.random.rand(50,50)
array3 = np.random.rand(100,100)
array4 = np.random.rand(100,100)
array5 = np.random.rand(200,200)
array6 = np.random.rand(200,200)

start = time.perf_counter()
matmul_numpy(array1,array2)
end = time.perf_counter()
np50t = end-start # run time of numpy matrices multiplicatiom size 50X50
array1 = array1.tolist()
array2 = array2.tolist()
start = time.perf_counter()
matmul_loops(array1,array2)
end = time.perf_counter()
r50t = end-start # run time of loops matrices multiplicatiom size 50X50

start = time.perf_counter()
matmul_numpy(array3,array4)
end = time.perf_counter()
np100t = end-start # run time of numpy matrices multiplicatiom size 100X100
array3 = array3.tolist()
array4 = array4.tolist()
start = time.perf_counter()
matmul_loops(array3,array4)
end = time.perf_counter()
r100t = end-start # run time of loops matrices multiplicatiom size 100X100

start = time.perf_counter()
matmul_numpy(array5,array6)
end = time.perf_counter()
np200t = end-start # run time of numpy matrices multiplicatiom size 200X200
array5 = array5.tolist()
array6 = array6.tolist()
start = time.perf_counter()
matmul_loops(array5,array6)
end = time.perf_counter()
r200t = end-start # run time of loops matrices multiplicatiom size 200X200

print(f"numpy runtime size 50X50:{np50t}, loops runtime size 50X50: {r50t}")
print(f"numpy runtime size 100X100:{np100t}, loops runtime size 100X100: {r100t}")
print(f"numpy runtime size 200X200:{np200t}, loops runtime size 200X200: {r200t}")

# print(np.allclose(matmul_numpy(array1, array2) , matmul_loops(array1.tolist(),array2.tolist())))
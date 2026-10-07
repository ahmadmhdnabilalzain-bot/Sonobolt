"""Exact bounded block maxima for mutable finite 2-D activation arrays."""
import heapq
import numpy as np


class BlockMaximum:
    def __init__(self,array,block_rows=256,budget=None):
        if array.ndim!=2 or not array.size or not np.isfinite(array).all():
            raise ValueError('Expected nonempty finite activation matrix')
        if isinstance(block_rows,bool) or not isinstance(block_rows,int) or block_rows<=0:
            raise ValueError('Expected positive block size')
        self.array=array
        self.block_rows=block_rows
        self.budget=budget
        self.current={}
        self.heap=[]
        self.generation=0
        self.update(0,len(array))

    def update(self,start,end):
        """Notify after modifications in half-open rows [start,end)."""
        if not 0<=start<=end<=len(self.array):
            raise ValueError('Invalid modified row range')
        if start==end:return
        for block in range(start//self.block_rows,(end-1)//self.block_rows+1):
            row=block*self.block_rows
            values=self.array[row:row+self.block_rows]
            if self.budget:self.budget('scanned_cells',values.size)
            flat=int(np.argmax(values))
            value=float(values.flat[flat])
            self.generation+=1
            entry=(-value,row*self.array.shape[1]+flat,self.generation,block)
            self.current[block]=entry
            heapq.heappush(self.heap,entry)
        # One live entry per block; stale entries never grow with song duration.
        if len(self.heap)>4*len(self.current):
            self.heap=list(self.current.values())
            heapq.heapify(self.heap)

    def maximum(self):
        while self.heap:
            entry=self.heap[0]
            if self.current[entry[3]]==entry:
                return -entry[0],entry[1]
            heapq.heappop(self.heap)
        raise ValueError('Empty maxima index')

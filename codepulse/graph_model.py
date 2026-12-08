"""Experimental PyTorch message-passing model, not a validated production ranker."""
import torch
from torch import nn
class ImpactGNN(nn.Module):
    def __init__(self,features=5,hidden=32):
        super().__init__(); self.inp=nn.Linear(features,hidden); self.msg=nn.Linear(hidden*2,hidden); self.out=nn.Linear(hidden,1)
    def forward(self,x,edges):
        h=self.inp(x).relu(); src,dst=edges
        for _ in range(2):
            agg=torch.zeros_like(h); agg.index_add_(0,dst,h[src]); degree=torch.zeros(len(h),device=h.device); degree.index_add_(0,dst,torch.ones_like(dst,dtype=h.dtype)); h=self.msg(torch.cat([h,agg/degree.clamp(min=1).unsqueeze(1)],dim=1)).relu()
        return self.out(h).squeeze(-1)

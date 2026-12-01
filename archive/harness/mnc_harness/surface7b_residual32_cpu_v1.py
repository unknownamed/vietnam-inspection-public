"""One fixed residual32 architecture; torch supplied explicitly, no import-time ML."""
ARCHITECTURE='Linear4096to1_plus_Linear32to1_no_bias_GELU_exact_Linear4096to32_v1'
PARAMETERS=135233
BASE_INIT_SHA='1b9f733243ccff359c60353e63241c9ada593b04eeabd3b4444514f77b4fd23a'
def make_model(torch):
 class Residual32(torch.nn.Module):
  def __init__(self):
   super().__init__()
   self.linear=torch.nn.Linear(4096,1,bias=True,device='cpu',dtype=torch.float32)
   self.hidden=torch.nn.Linear(4096,32,bias=True,device='cpu',dtype=torch.float32)
   self.residual_output=torch.nn.Linear(32,1,bias=False,device='cpu',dtype=torch.float32)
   with torch.no_grad():self.residual_output.weight.zero_()
  def forward(self,u):
   return self.linear(u)+self.residual_output(torch.nn.functional.gelu(self.hidden(u),approximate='none'))
 model=Residual32()
 if sum(p.numel() for p in model.parameters())!=PARAMETERS:raise ValueError('fixed_residual32_parameter_count')
 return model

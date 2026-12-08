import json
from .demo import dataset
from .model import train
if __name__=='__main__':
    _,metrics=train(dataset()); print(json.dumps(metrics,indent=2))

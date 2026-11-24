import argparse
from app.demo import seed_portfolio

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--count',type=int,default=100)
    parser.add_argument('--seed',type=int,default=42)
    args=parser.parse_args()
    seed_portfolio(args.count,args.seed)
    print('Deterministic simulated portfolio is ready. Existing demo workspaces are preserved.')

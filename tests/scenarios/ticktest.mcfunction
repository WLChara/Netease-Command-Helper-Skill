# tick.json：每刻执行 vip/tick，每 100 刻发 1 金币，满 10 换钻石
tag Steve add vip
#sim:tick 99
#sim:expect not score Steve coins 1..
#sim:tick 1
#sim:expect score Steve coins 1
#sim:tick 900
#sim:expect score Steve coins 0
#sim:expect item @a[name=Steve] diamond 1

#coding:gbk

#导入常用库

##### 该文件为回测文件
import pandas as pd
import numpy as np
import datetime
import talib
import time
blackstock=[]
pre_line1=[]
pre_line5=[]
pre_line10=[]
pre_line20=[]
def init(C):
    C.trade_code_list = C.get_stock_list_in_sector("五十测试")#设置股票池
    C.set_universe (C.trade_code_list)
    C.stock=C.get_universe()[0]
    print(C.trade_code_list)
    # 设定买入印花税为 0，卖出印花税为 0.001，开仓手续费和平仓（平昨）手续费均为万二，平今手续费为 0，最小手续费为 5
    commissionList = [0,0.00005, 0.00015, 0.00015, 0, 3]
    C.set_commission(0, commissionList)
    #设置回测时间及账号
    C.start = '2025-01-01 00:00:00'
    C.end = '2025-12-31 15:00:00'
    C.accountid='1111'
    C.lineN=1        #均线参数 5分钟均线
    C.line1=1*12*4
    C.line5=5*12*4
    C.line10=9*12*4
    C.line20=18*12*4
    C.amount =10000 #单笔买入金额 触发买入信号后买入指定金额
    print ('init')
def handlebar(C):
    global blackstock 
    global pre_line1 
    global pre_line5 
    global pre_line10 
    global pre_line20 
    for stockcode in C.trade_code_list:
        print ('handlebar------------start'+str(stockcode))
        now = datetime.datetime.now()
        now_time = now.strftime('%H%M%S')
        bar_date = timetag_to_datetime(C.get_bar_timetag(C.barpos), '%Y%m%d%H%M%S')
        print(bar_date)
        local_data = C.get_local_data(stockcode, end_time = bar_date, period = '5m', divid_type = 'front', count =865)
        sorted_keys = sorted(local_data.keys())
        close_list = [local_data[i]['close'] for i in sorted_keys]
        if len(close_list) <1:
            print(bar_date, '行情不足 跳过')
            return
        #计算各均线周期    
        lineN_mean = round(np.mean(close_list[-C.lineN:]),3)
        pre_line1 = np.mean(close_list[-C.line1-1: -1])
        pre_line5 = np.mean(close_list[-C.line5-1: -1])
        pre_line10 = np.mean(close_list[-C.line10-1: -1])
        pre_line20 = np.mean(close_list[-C.line20-1: -1])
        account = get_trade_detail_data(C.accountid, 'stock', 'account')
        account = account[0]
        available_cash = int(account.m_dAvailable)
        #获取账号资金
        holdings = get_trade_detail_data(C.accountid, 'stock', 'position',)
        holdingsC= {i.m_strInstrumentID + '.' + i.m_strExchangeID : i.m_nCanUseVolume for i in holdings}
        holdingC_vol = holdingsC[stockcode] if stockcode in holdingsC else 0
        holdingsVolume= {i.m_strInstrumentID + '.' + i.m_strExchangeID : i.m_nVolume for i in holdings}
        holdingVolume_vol = holdingsVolume[stockcode] if stockcode in holdingsVolume else 0
        holdingsRate= {i.m_strInstrumentID + '.' + i.m_strExchangeID : i.m_dProfitRate for i in holdings}
        holdingRate= holdingsRate[stockcode] if stockcode in holdingsRate else 0
        vol = int(C.amount /close_list[-1] / 100) * 100 #买入数量 向下取整到100的整数倍
        #计算行情百分位的设置，如果是小时需要乘以4等
        #Kcount=96N
        #lowKcount=100
        localDay_data = C.get_local_data(stockcode, end_time = bar_date, period = '5m', divid_type = 'front',count=120)
        sortedDay_keys = sorted(localDay_data.keys())
        high_list = [localDay_data[i]['high'] for i in sortedDay_keys]
        maxHigh=max(high_list)
        low_list = [localDay_data[i]['low'] for i in sortedDay_keys]
        minLow=min(low_list)
        curPrice=close_list[-1]
        price1=maxHigh-minLow
        price2=curPrice-minLow
        price3=price2/price1*100
        price4=minLow/maxHigh*100
            #print("price3="+str(price3))  
##########买进设置#######################################
        time0='09:30'
        time1='10:30'
        time2='13:30'
        nowtime=bar_date[8:12]
        if stockcode not in blackstock and stockcode not in holdings and holdingVolume_vol == 0 and determine(nowtime,time0)==1:

            if lineN_mean>pre_line10 :
                print('close_list[-1]='+str(close_list[-1])) 
                passorder(23, 1101,C.accountid, stockcode, 14, -1, vol,1, C)
                print(f"{bar_date} 条件1开仓") 
                C.draw_text(1, 1, '开')
# minLow*1.025<current_line1<minLow*1.035  and minLow>pre_line20 and minLowD<pre_line20*1.025
            elif  price3>50  and lineN_mean<pre_line10*1.1:#and lineN_mean>pre_line1 and lineN_mean>pre_line10
                print('close_list[-1]='+str(close_list[-1])) 
                passorder(23, 1101,C.accountid, stockcode, 14, -1, vol,1, C)
                print(f"{bar_date} 条件1开仓") 
                C.draw_text(1, 1, '开')



####卖出设置

        if  stockcode not in blackstock and  holdingC_vol > 0 and holdingRate < -0.02 and lineN_mean<pre_line1 :#更好
            print('close_list[-1]='+str(close_list[-1]))
            passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
            print(f"{bar_date} 平仓")
            C.draw_text(1, 1, '平')
            blackstock.append(stockcode)
        elif  stockcode not in blackstock and  holdingC_vol > 0 :#更好and  pre_line5<pre_line20*1.03 and holdingRate >0 
            if maxHigh>pre_line5 and lineN_mean<pre_line5 and pre_line5<pre_line10 :
            #if pre_lineHigh>pre_line5 and pre_line5<pre_line10 and lineN_mean<pre_line5 and lineN_mean<pre_line1: and holdingRate >0
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)

            elif maxHigh>pre_line10*1.01 and lineN_mean<pre_line10 :
            #if lineN_mean<pre_line10:
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)
            elif maxHigh>pre_line20*1.01 and lineN_mean<pre_line20 :
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)

            elif maxHigh>pre_line20*1.08 and lineN_mean< pre_line5:
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)
            elif  maxHigh>pre_line20*1.15 and lineN_mean<maxHigh*0.96:
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1,holdingC_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)


    bar_date = timetag_to_datetime(C.get_bar_timetag(C.barpos), '%Y%m%d%H%M%S')
    hour = int(bar_date[8:10])
    if hour==15:
        blackstock =[]

def pre_line(C):
    for stockcode in C.trade_code_list:
        print ('handlebar------------start'+str(stockcode))
        now = datetime.datetime.now()
        now_time = now.strftime('%H%M%S')
        bar_date = timetag_to_datetime(C.get_bar_timetag(C.barpos), '%Y%m%d%H%M%S')
        local_data = C.get_local_data(stockcode, end_time = bar_date, period = '1d', divid_type = 'front', count =20)
        sorted_keys = sorted(local_data.keys())
        close_list = [local_data[i]['close'] for i in sorted_keys]
        if len(close_list) <1:
            print(bar_date, '行情不足 跳过')
            return
        #计算各均线周期    

        pre_line1 = np.mean(close_list[-C.line1-1: -1])
        pre_line5 = np.mean(close_list[-C.line5-1: -1])
        pre_line10 = np.mean(close_list[-C.line10-1: -1])
        pre_line20 = np.mean(close_list[-C.line20-1: -1])
        pre_line1.append(stockcode)
        pre_line5.append(stockcode)
        pre_line10.append(stockcode)
        pre_line20.append(stockcode)
def determine(x,y):
    ch=int(y.split(':')[0])
    cm=int(y.split(':')[1])
    h=int(x[:2]) 
    m=int(x[2:])
    if h>ch:
        r=1
    elif h==ch:
        if m>cm:
            r=1 
        else:
            r=0 
    else:
        r=0
    return r


'''
###好用的指标
        elif stockcode not in holdings and  holdingVolume_vol == 0 and lineM_mean <pre_lineM :#上升跌趋势and (line3M_mean-lineM_mean )<(pre_line3M-pre_lineM)
            if pre_line5<line5_mean and  lineN_mean<pre_line1*1.03 and determine(nowtime,time2)==1:
                print('close_list[-1]='+str(close_list[-1])) 
                passorder(23, 1102,C.accountid, stockcode, 13, -1, 20000,1, C)
                print(f"{bar_date} 条件1开仓")
                C.draw_text(1, 1, '开')
            elif pre_line5<pre_line10 and lineN_mean<pre_line5 and lineN_mean<pre_line1*0.995:
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingVolume_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)
        elif  holdingVolume_vol > 0 and  pre_line5>pre_line20*1.03:#更好
            if  lineN_mean<maxHigh*0.97 :
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingVolume_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)

        if   holdingC_vol > 0 and holdingRate < -0.015 :#更好        #if  holdingVolume_vol > 0 and lineN_mean<line10_mean :#更好
            print('close_list[-1]='+str(close_list[-1]))
            passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
            print(f"{bar_date} 平仓")
            C.draw_text(1, 1, '平')
            blackstock.append(stockcode)
        elif holdingC_vol > 0 and  price3<60:#更好and  pre_line5<pre_line20*1.03 and holdingRate >0 
            if  lineN_mean<pre_line10 :
            #if lineN_mean<pre_line10:
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)
            #if  minLow*1.035<lineN_mean  and minLow<pre_line20   and lineN_mean>pre_line1 and lineN_mean<pre_line2*1.03:


'''








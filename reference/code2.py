策略二########################################
#coding:gbk

#导入常用库
import pandas as pd
import numpy as np
import datetime
import talib
import time
blackstock=[]
def init(C):
    C.trade_code_list = C.get_stock_list_in_sector("五十测试")#设置股票池
    C.set_universe (C.trade_code_list)
    C.stock=C.get_universe()[0]
    print(C.trade_code_list)
    # 设定买入印花税为 0，卖出印花税为 0.001，开仓手续费和平仓（平昨）手续费均为万二，平今手续费为 0，最小手续费为 5
    commissionList = [0,0.00005, 0.00015, 0.00015, 0, 3]
    C.set_commission(0, commissionList)
    #设置回测时间及账号
    C.start = '2024-12-31 00:00:00'
    C.end = '2025-12-31 15:00:00'
    C.accountid='1111'
    C.lineN=1        #均线参数 5分钟均线
    C.line2=2*12*4
    C.line1=1*12*4
    C.line5=5*12*4
    C.line10=9*12*4  #均线参数 9天均线12*4*4
    C.line20=18*12*4  #均线参数 20天均线4*12*20
    C.lineLow=1*12*4
    C.lineHigh=2*12*4

    C.amount =10000 #单笔买入金额 触发买入信号后买入指定金额
    print ('init')
def handlebar(C):
    global blackstock 
    for stockcode in C.trade_code_list:
        print ('handlebar------------start'+str(stockcode))
        now = datetime.datetime.now()
        now_time = now.strftime('%H%M%S')
        bar_date = timetag_to_datetime(C.get_bar_timetag(C.barpos), '%Y%m%d%H%M%S')
        print(bar_date)
        local_data = C.get_local_data(stockcode, end_time = bar_date, period = '5m', divid_type = 'front', count =960)
        sorted_keys = sorted(local_data.keys())
        close_list = [local_data[i]['close'] for i in sorted_keys]
        high_list = [local_data[i]['high'] for i in sorted_keys]
        low_list = [local_data[i]['low'] for i in sorted_keys]
        local_dataN = C.get_local_data(stockcode, end_time = bar_date, period = '1m', divid_type = 'front', count =960)
        sorted_keysN = sorted(local_dataN.keys())
        close_listN = [local_dataN[i]['close'] for i in sorted_keysN]
        if len(close_list) <1:
            print(bar_date, '行情不足 跳过')
            return
        #计算各均线周期    
        lineN_mean = round(np.mean(close_list[-C.lineN:]),3)
        line2_mean = round(np.mean(close_list[-C.line2:]),3)
        line1_mean = round(np.mean(close_list[-C.line1:]),3)
        line5_mean = round(np.mean(close_list[-C.line5:]),3)
        lineLow_mean = round(np.mean(low_list[-C.lineLow:]),3)
        lineHigh_mean = round(np.mean(high_list[-C.lineHigh:]),3)
        line10_mean =round(np.mean(close_list[-C.line10:]),3)
        line20_mean = round(np.mean(close_list[-C.line20:]),3)
        pre_lineLow = np.mean(low_list[-C.lineLow-1: -1])
        pre_lineHigh = np.mean(high_list[-C.lineHigh-1: -1])
        pre_line1 = np.mean(close_list[-C.line1-1: -1])
        pre_line2 = np.mean(close_list[-C.line2-1: -1])
        pre_line5 = np.mean(close_list[-C.line5-1: -1])
        pre_line10 = np.mean(close_list[-C.line10-1: -1])
        pre_line20 = np.mean(close_list[-C.line20-1: -1])
        pre_lineN = np.mean(close_list[-C.lineN-1: -1])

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
        #Kcount=96
        #lowKcount=100
        localDay_data = C.get_local_data(stockcode, end_time = bar_date, period = '5m', divid_type = 'front',count=240)
        sortedDay_keys = sorted(localDay_data.keys())
        high_listK = [localDay_data[i]['high'] for i in sortedDay_keys]
        maxHigh=max(high_listK)
#maxHigh=max(high_listK)
        low_listK = [localDay_data[i]['low'] for i in sortedDay_keys]
        minLow=min(low_listK)
        #if(len(high_listK)>lowKcount):
            #maxHigh=max(high_listK)
            #minLow=min(low_listK)
        localD_data = C.get_local_data(stockcode, end_time = bar_date, period = '5m', divid_type = 'front',count=48)
        sortedD_keys = sorted(localD_data.keys())
        high_listD = [localD_data[i]['high'] for i in sortedD_keys]
        maxHighD=max(high_listD)
        low_listD = [localD_data[i]['low'] for i in sortedD_keys]
        minLowD=min(low_listD)
##########买进设置#######################################
        time0='09:30'
        time1='10:30'
        time2='13:30'
        nowtime=bar_date[8:12]
        if stockcode not in blackstock and stockcode not in holdings and holdingVolume_vol == 0 and determine(nowtime,time0)==1:
            #if  minLow*1.035<lineN_mean  and minLow<pre_line20   and lineN_mean>pre_line1 and lineN_mean<pre_line2*1.03:
            if  minLow*1.03<lineN_mean  and minLow<pre_line20 and minLowD<pre_line20*1.035 and lineN_mean>pre_line1 and lineN_mean<pre_line2*1.035:
                print('close_list[-1]='+str(close_list[-1])) 
                passorder(23, 1101,C.accountid, stockcode, 14, -1, vol,1, C)
                print(f"{bar_date} 条件1开仓") 
                C.draw_text(1, 1, '开')
            elif  minLow*1.025<lineN_mean  and minLow>pre_line20 and minLowD<pre_line20*1.025 and lineN_mean>pre_line1 and lineN_mean<pre_line2*1.025:
                print('close_list[-1]='+str(close_list[-1])) 
                passorder(23, 1101,C.accountid, stockcode, 14, -1, vol,1, C)
                print(f"{bar_date} 条件1开仓") 
                C.draw_text(1, 1, '开')
            elif pre_line10>pre_line20*1.02 and lineN_mean>pre_line10  and pre_lineLow<pre_line10 and lineN_mean<pre_line2*1.03:
                print('close_list[-1]='+str(close_list[-1])) 
                passorder(23, 1101,C.accountid, stockcode, 14, -1, vol,1, C)
                print(f"{bar_date} 条件1开仓") 
                C.draw_text(1, 1, '开')
            elif lineN_mean<pre_line20*0.91:
                print('close_list[-1]='+str(close_list[-1])) 
                passorder(23, 1101,C.accountid, stockcode, 14, -1, vol,1, C)
                print(f"{bar_date} 条件1开仓") 
                C.draw_text(1, 1, '开')
        elif  stockcode not in holdings and holdingVolume_vol == 0 and determine(nowtime,time0)==1:
            if lineN_mean<pre_line20*0.88 :
                print('close_list[-1]='+str(close_list[-1])) 
                passorder(23, 1101,C.accountid, stockcode, 14, -1, vol,1, C)
                print(f"{bar_date} 条件1开仓") 
                C.draw_text(1, 1, '开')




####卖出设置

        time1='10:30'
        if  stockcode not in blackstock and  holdingC_vol > 0 and holdingRate < -0.015 and lineN_mean<pre_line1 and determine(nowtime,time0)==1:#更好
        #if  holdingVolume_vol > 0 and lineN_mean<line10_mean :#更好
            print('close_list[-1]='+str(close_list[-1]))
            passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
            print(f"{bar_date} 平仓")
            C.draw_text(1, 1, '平')
            blackstock.append(stockcode)
        elif  stockcode not in blackstock and  holdingC_vol > 0 :#更好and  pre_line5<pre_line20*1.03 and holdingRate >0 
            if maxHighD>pre_line5 and lineN_mean<pre_line5 and pre_line5<pre_line10 :
            #if pre_lineHigh>pre_line5 and pre_line5<pre_line10 and lineN_mean<pre_line5 and lineN_mean<pre_line1: and holdingRate >0
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)

            elif pre_lineHigh>pre_line10 and lineN_mean<pre_line10 :
            #if lineN_mean<pre_line10:
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)
            elif pre_lineHigh>pre_line20 and lineN_mean<pre_line20 :
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)

            elif pre_lineHigh>pre_line20*1.08 and lineN_mean< pre_line5:
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1, holdingC_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)
            elif  pre_lineHigh>pre_line20*1.15 and lineN_mean<maxHigh*0.96:
                print('close_list[-1]='+str(close_list[-1]))
                passorder(24, 1101, C.accountid, stockcode, 14, -1,holdingC_vol, 1,C)
                print(f"{bar_date} 平仓")
                C.draw_text(1, 1, '平')
                blackstock.append(stockcode)
    bar_date = timetag_to_datetime(C.get_bar_timetag(C.barpos), '%Y%m%d%H%M%S')
    hour = int(bar_date[8:10])
    if hour==15:
        blackstock =[]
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


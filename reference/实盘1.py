#coding:gbk

#### 该文件为实盘文件
import pandas as pd
import numpy as np
import datetime
import time
blackstock=[]
"""
说明：通过计算快慢均线及股价位置，在合适时抄底买进，适当持股，死叉时做卖出
"""

class a():
    pass
A = a() #创建空的类的实例 用来保存委托状态 
#ContextInfo对象在盘中每次handlebar调用前都会被深拷贝, 如果调用handlebar的分笔不是k线最后分笔 ContextInfo会被回退到深拷贝的内容 所以ContextInfo不能用来记录快速交易的信号

def init(C):
    A.acct= '36' #账号为模型交易界面选择账号
    A.acct_type= 'STOCK' #账号类型为模型交易界面选择账号
    A.amount = 10000 #单笔买入金额 触发买入信号后买入指定金额
    A.lineM=5 #均线参数 4*12*9 M
    A.line2M=20
    A.lineN=1
    A.line2N=720
    A.line3N=10
    A.line1=1   #1天底线快线周期
    A.lineLow=1 
    A.line5=4  #5天底线周期
    A.line10=10   #10天快线周期
    A.line20=20   #20天慢线周期#20天慢线周期
    A.waiting_dict={}
    A.waiting_list = [] #未查到委托列表 存在未查到委托情况暂停后续报单 防止超单
    A.all_order_ref_dict={}
    A.buy_code = 23 if A.acct_type == 'STOCK' else 33 #买卖代码 区分股票 与 两融账号
    A.sell_code = 24 if A.acct_type == 'STOCK' else 34
    C.trade_code_list = C.get_stock_list_in_sector("五十测试")
    print(C.trade_code_list)
    commissionList = [0,0.001, 0.0002, 0.0002, 0, 5]
    # 设定买入印花税为 0，卖出印花税为 0.001，开仓手续费和平仓（平昨）手续费均为万二，平今手续费为 0，最小手续费为 5
    C.set_commission(0, commissionList)
    #设置股票池 订阅品种行情
    #C.set_universe (C.trade_code_list)
    #C.set_universe([A.stock])

def handlebar(C):
    global blackstock 
    if not C.is_last_bar():
        return

    now = datetime.datetime.now()
    now_time = now.strftime('%H%M%S')
    bar_date = timetag_to_datetime(C.get_bar_timetag(C.barpos), '%Y%m%d%H%M%S')
        #跳过非交易时间
    if now_time < '092500' or now_time > "183000":
        print('----------------非交易时间---跳过--------------')
        return
    account = get_trade_detail_data(A.acct, A.acct_type, 'account')
    if len(account)==0:
        print(f'账号{A.acct} 未登录 请检查')
        return
    account = account[0]
    available_cash = int(account.m_dAvailable)
    if len(A.waiting_dict)>0:  
        refresh_waiting_dict(ContextInfo)#更新委托状态记录
            #account = account[0]
    holdings = get_trade_detail_data(A.acct, A.acct_type, 'position')
    holdingsV = {i.m_strInstrumentID + '.' + i.m_strExchangeID : i.m_nVolume for i in holdings}
    holdingsC = {i.m_strInstrumentID + '.' + i.m_strExchangeID : i.m_nCanUseVolume for i in holdings}
    for stockcode in C.trade_code_list:
        holdingV_vol = holdingsV[stockcode] if stockcode in holdingsV else 0
        holdingC_vol = holdingsC[stockcode] if stockcode in holdingsC else 0
            #如果有未查到委托 查询委托
        if A.waiting_list:
            found_list = []
            orders = get_trade_detail_data(A.acct, A.acct_type, 'order')
            for order in orders:
                if order.m_strRemark in A.waiting_list:
                    found_list.append(order.m_strRemark)
            A.waiting_list = [i for i in A.waiting_list if i not in found_list]
        if A.waiting_list:
            print(f"当前有未查到委托 {A.waiting_list} 暂停后续报单")
            return

        ##############################交易获取数据开始################################################
        market_data=C.get_market_data_ex(['close','low'],[stockcode],period='1d',count=30,\
            dividend_type='front',fill_data=True,subscribe=True)  #需在QMT数据管理里手动补充好A.line5+1天的日线数据
        market_data字典=market_data[stockcode].to_dict('index')
        sorted_keys = sorted(market_data字典.keys())
        close_list = [market_data字典[i]['close'] for i in sorted_keys]
        low_list = [market_data字典[i]['low'] for i in sorted_keys]
        print(close_list)

        market_dataN=C.get_market_data_ex(['close','low'],[stockcode],period='1m',count=720,\
            dividend_type='front',fill_data=True,subscribe=True)  #需在QMT数据管理里手动补充好A.line5+1天的日线数据
        market_dataN字典=market_dataN[stockcode].to_dict('index')
        sorted_keys = sorted(market_dataN字典.keys())
        close_listN = [market_dataN字典[i]['close'] for i in sorted_keys]
        #print(close_list)

        market_dataM=C.get_market_data_ex(['close'],['399001'],period='1d',count=70,\
            dividend_type='front',fill_data=True,subscribe=True)  #需在QMT数据
        market_dataM字典=market_data[stockcode].to_dict('index')
        sorted_keys = sorted(market_dataM字典.keys())
        close_listM = [market_dataM字典[i]['close'] for i in sorted_keys]

        Kcount=144
        lowKcount=1
        localDay_data = C.get_local_data(stockcode, end_time = bar_date, period = '5m', divid_type = 'front',count=Kcount)
        sortedDay_keys = sorted(localDay_data.keys())
        high_listK = [localDay_data[i]['high'] for i in sortedDay_keys]
        low_listK = [localDay_data[i]['low'] for i in sortedDay_keys]
        if(len(high_listK)>lowKcount):
            maxHigh=max(high_listK)
            minLow=min(low_listK)
            ##############################交易获取数据结束################################################
        if len(close_list) < max(A.line1, A.line20)+1:
            print(f'{stockcode}行情长度不足(新上市或最近有停牌) 跳过运行')
            #A.过滤行情不足列表.append(stockcode)
            continue
        current_lineM = np.mean(close_listM[-A.lineM:])
        current_line2M = np.mean(close_listM[-A.line2M:])
        pre_lineM = np.mean(close_listM[-A.lineM-1: -1])
        pre_line2M = np.mean(close_listM[-A.line2M-1: -1])
        current_lineN = np.mean(close_listN[-A.lineN:])
        current_line2N = np.mean(close_listN[-A.line2N:])
        current_line3N = np.mean(close_listN[-A.line3N:])
        current_lineLow = np.mean(low_list[-A.lineLow:])
        current_line1 = np.mean(close_list[-A.line1:])
        current_line5 = np.mean(close_list[-A.line5:])
        current_line10 = np.mean(close_list[-A.line10:])
        current_line20 = np.mean(close_list[-A.line20:])
        pre_lineLow = np.mean(low_list[-A.lineLow-1: -1])
        pre_line1 = np.mean(close_list[-A.line1-1: -1])
        pre_line5 = np.mean(close_list[-A.line5-1: -1])
        pre_line10 = np.mean(close_list[-A.line10-1: -1])
        pre_line20 = np.mean(close_list[-A.line20-1: -1])
        pre_line20Q = np.mean(close_list[-A.line20-2: -1])
        vol = int(A.amount / close_list[-1] / 100) * 100 #买入数量

##########买入交易设置一####################################### 
        if now_time > "092900" and stockcode not in blackstock and A.amount < available_cash and vol >= 100 and holdingV_vol ==100 and pre_line5<pre_line20*1.06\
            and current_line5 > pre_line5 and  current_line1<pre_line1*1.03 and  current_line1<pre_line10*1.03:
                if stockcode in A.waiting_dict:
                    continue
                msg = f"0530随波逐流 {stockcode} 买入 {vol}股"
                passorder(A.buy_code, 1101, A.acct, stockcode, 14, -1, vol, '0530随波逐流', 1 , msg, C)
                print(msg)
                A.waiting_dict[stockcode]= msg
                A.all_order_ref_dict[msg]= time.time()

#补充买入项目结束
##########卖出交易设置一####################################### 
        if now_time < "103000" and holdingC_vol>110 and current_line1<pre_line1*0.99:
            if pre_line5>pre_line10 and current_line1<pre_line10 :
                if stockcode in A.waiting_dict:
                    continue
                msg = f"0530随波逐流 {stockcode}  卖出股票"
                passorder(A.sell_code, 1101, A.acct, stockcode, 14, -1,holdingC_vol*0.95//100*100, '0530随波逐流',1 , msg, C)
                print(msg)
                A.waiting_dict[stockcode]= msg
                A.all_order_ref_dict[msg]= time.time()
                blackstock.append(stockcode)
            elif pre_line5<pre_line10 and current_line1<pre_line5 :
                if stockcode in A.waiting_dict:
                    continue
                msg = f"0530随波逐流 {stockcode}  卖出股票"
                passorder(A.sell_code, 1101, A.acct, stockcode, 14, -1,holdingC_vol*0.95//100*100, '0530随波逐流',1 , msg, C)
                print(msg)
                A.waiting_dict[stockcode]= msg
                A.all_order_ref_dict[msg]= time.time()
                blackstock.append(stockcode)
        elif now_time > "103000" and holdingC_vol>110 and current_line1<pre_line1 and pre_line5<pre_line20*1.06:
            if pre_line5>pre_line10 and current_line1<pre_line10 :
                if stockcode in A.waiting_dict:
                    continue
                msg = f"0530随波逐流 {stockcode}  卖出股票"
                passorder(A.sell_code, 1101, A.acct, stockcode, 14, -1,holdingC_vol*0.95//100*100, '0530随波逐流',1 , msg, C)
                print(msg)
                A.waiting_dict[stockcode]= msg
                A.all_order_ref_dict[msg]= time.time()
                blackstock.append(stockcode)
            elif pre_line5<pre_line10 and current_line1<pre_line5 :
                if stockcode in A.waiting_dict:
                    continue
                msg = f"0530随波逐流 {stockcode}  卖出股票"
                passorder(A.sell_code, 1101, A.acct, stockcode, 14, -1,holdingC_vol*0.95//100*100, '0530随波逐流',1 , msg, C)
                print(msg)
                A.waiting_dict[stockcode]= msg
                A.all_order_ref_dict[msg]= time.time()
                blackstock.append(stockcode)

        elif now_time < "103000" and holdingC_vol>100  and pre_line5>pre_line20*1.06 and current_line1<pre_line1*0.99 :
            if current_line1<maxHigh*0.97:
                if stockcode in A.waiting_dict:
                    continue
                msg = f"0530随波逐流 {stockcode}  卖出股票"
                passorder(A.sell_code, 1101, A.acct, stockcode, 14, -1,holdingC_vol*0.95//100*100, '0530随波逐流',1 , msg, C)
                print(msg)
                A.waiting_dict[stockcode]= msg
                A.all_order_ref_dict[msg]= time.time()
                blackstock.append(stockcode)
        elif now_time >"103000" and holdingC_vol>100  and pre_line5>pre_line20*1.06 and current_line1<pre_line1:
            if  current_line1<maxHigh*0.97:
                if stockcode in A.waiting_dict:
                    continue
                msg = f"0530随波逐流 {stockcode}  卖出股票"
                passorder(A.sell_code, 1101, A.acct, stockcode, 14, -1,holdingC_vol*0.95//100*100, '0530随波逐流',1 , msg, C)
                print(msg)
                A.waiting_dict[stockcode]= msg
                A.all_order_ref_dict[msg]= time.time()
                blackstock.append(stockcode)
def refresh_waiting_dict(C):  
    order_list = get_trade_detail_data(A.acct, 'stock','order','0530随波逐流') #查询成交信息
    ref_dict = {i.m_strRemark : int(i.m_nOrderStatus) for i in order_list} #投资备注字典
    del_list = [] #空列表给下面用
    for stk in A.waiting_dict:
        if A.waiting_dict[stk] in ref_dict and ref_dict[A.waiting_dict[stk]] in [56, 53, 54]:
            #查到对应投资备注 且状态为成交 / 已撤 / 部撤， 从等待字典中删除
            print(f'查到投资备注 {A.waiting_dict[stk]}，的委托 状态{ref_dict[A.waiting_dict[stk]]} (56已成 53部撤 54已撤)从等待字典中删除')
            del_list.append(stk)
    if A.waiting_dict[stk] in ref_dict and ref_dict[A.waiting_dict[stk]] == 57:
            #委托状态是废单的 也停止等待
            print(f"投资备注为{A.waiting_dict[stk]}的委托状态为废单 停止等待")
            del_list.append(stk)
    for stk  in del_list: #列表里的从备注字典里删除
        del A.waiting_dict[stk] 


def 撤单(C):

    市场最新时间=get_market_time("SH")

    #查委托信息，撤超时委托
    买卖委托信息 = get_trade_detail_data(A.acct, 'stock', 'order','0530随波逐流')
    #print(委托列表)

    if 市场最新时间 >= 92000 and 市场最新时间 <= 93100:#指定的范围內不撤单
        pass
    elif 市场最新时间 >= 113000 and 市场最新时间 <= 130000:#指定的范围內不撤单
        pass

    else :
        for i in 买卖委托信息:
        #非本策略 本次运行记录的委托 不撤
            if i.m_strRemark not in A.all_order_ref_dict: #投资备注的委托不在委托更新字典
                continue
            #委托后 时间不到撤单等待时间的 不撤
            if time.time() - A.all_order_ref_dict[i.m_strRemark] < 30:
                continue
            #对所有可撤状态的委托 撤单
            if i.m_nOrderStatus in [48,49,50,51,52,55,86,255]:
                投资备注对应的委托号字典表={}

                stk_1=i.m_strInstrumentID + '.' + i.m_strExchangeID

                if i.m_strRemark in A.all_order_ref_dict: #投资备注的委托在委托更新字典
                    if stk_1 in A.waiting_dict: #主图股票在拥股持仓和在委托股票代码容器
                        投资备注对应的委托号字典表[i.m_strRemark]=i.m_strOrderSysID
                        #print(投资备注对应的委托号字典表[i.m_strRemark])
                        最新本策略委托号=投资备注对应的委托号字典表[i.m_strRemark]

                        委托信息表= get_value_by_order_id(最新本策略委托号,A.acct, 'stock', 'order')
                        #print(委托信息表)

                        if "买" in 委托信息表.m_strOptName \
                            and time.time() - A.all_order_ref_dict[i.m_strRemark] >= 30:

                            print(f'有本策略可撤委托，委托号：{最新本策略委托号}')
                            print(f"撤买单 投资备注为： {委托信息表.m_strRemark}")
                            cancel(最新本策略委托号,A.acct,'stock',C)

                        if "卖" in 委托信息表.m_strOptName\
                            and time.time() - A.all_order_ref_dict[i.m_strRemark] >= 30:

                            print(f'有本策略可撤委托，委托号：{最新本策略委托号}')
                            print(f"撤卖单 投资备注为 {委托信息表.m_strRemark}")
                            cancel(最新本策略委托号,A.acct,'stock',C)

'''
def refresh_waiting_dict(C):  
    
    order_list = get_trade_detail_data(A.acct, 'stock','order','0530随波逐流') #查询成交信息
    ref_dict = {i.m_strRemark : int(i.m_nOrderStatus) for i in order_list} #投资备注字典
    del_list = [] #空列表给下面用
    for stk in A.waiting_dict:
        if A.waiting_dict[stk] in ref_dict and ref_dict[A.waiting_dict[stk]] in [56, 53, 54]:
            #查到对应投资备注 且状态为成交 / 已撤 / 部撤， 从等待字典中删除
            print(f'查到投资备注 {A.waiting_dict[stk]}，的委托 状态{ref_dict[A.waiting_dict[stk]]} (56已成 53部撤 54已撤)从等待字典中删除')
            del_list.append(stk)


        if A.waiting_dict[stk] in ref_dict and ref_dict[A.waiting_dict[stk]] == 57:
            #委托状态是废单的 也停止等待
            print(f"投资备注为{A.waiting_dict[stk]}的委托状态为废单 停止等待")
            del_list.append(stk)
    for stk  in del_list: #列表里的从备注字典里删除
        del A.waiting_dict[stk] 
        
##########卖出设置############sell_condition_1 = (A.ma_1d < A.ma_9d) and (A.ma_4d < A.ma_9d)
        if holding_vol>0  and now_time < "103000" and current_line1 <pre_line10 and current_line1<pre_line1*0.99:
            if stockcode in A.waiting_dict:
                continue
            msg = f"0530随波逐流 {stockcode}  卖出 {holdings[stockcode]}股"
            passorder(A.sell_code, 1101, A.acct, stockcode, 14, -1,holdings[stockcode], '0530随波逐流',1 , msg, C)
            print(msg)
            A.waiting_dict[stockcode]= msg
        elif holding_vol>0  and now_time > "103000" and current_line1 <pre_line10 and current_line1<pre_line1:
            if stockcode in A.waiting_dict:
                continue
            msg = f"0530随波逐流 {stockcode}  卖出 {holdings[stockcode]}股"
            passorder(A.sell_code, 1101, A.acct, stockcode, 14, -1,holdings[stockcode], '0530随波逐流',1 , msg, C)
            print(msg)
            A.waiting_dict[stockcode]= msg
        elif holding_vol>0 and  maxHigh>pre_line20*1.15 and current_lineN <current_line2N:
            if stockcode in A.waiting_dict:
                continue
            msg = f"0530随波逐流 {stockcode}  卖出 {holdings[stockcode]}股"
            passorder(A.sell_code, 1101, A.acct, stockcode, 14, -1,holdings[stockcode], '0530随波逐流',1 , msg, C)
            print(msg)
            A.waiting_dict[stockcode]= msg
            #高开低走
        elif holding_vol>0 and current_line1 > pre_line20*1.2 and current_lineN <current_line3N:
            if stockcode in A.waiting_dict:
                continue
            msg = f"0530随波逐流 {stockcode}  卖出 {holdings[stockcode]}股"
            passorder(A.sell_code, 1101, A.acct, stockcode, 14, -1,holdings[stockcode], '0530随波逐流',1 , msg, C)
            print(msg)
            A.waiting_dict[stockcode]= msg


'''




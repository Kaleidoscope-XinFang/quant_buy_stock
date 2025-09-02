# -*- coding: gbk -*-
"""
QMT量化交易实盘框架
基于均线策略的实时量化交易系统

作者: AI Assistant  
版本: 1.0
创建时间: 2025-01-06

功能特点:
1. 完整的实盘交易订单管理
2. 多层次风险控制机制
3. 实时委托状态跟踪
4. 智能撤单管理
5. 资金和仓位控制
6. 多时间周期技术分析

依赖的QMT框架函数:
- C.get_stock_list_in_sector()
- C.get_market_data_ex()
- C.get_local_data()
- C.is_last_bar()
- get_trade_detail_data()
- get_market_time()
- passorder()
- cancel()
- get_value_by_order_id()
- timetag_to_datetime()
"""

import pandas as pd
import numpy as np
import datetime
import time

# ==================== 全局状态管理类 ====================

class LiveTradingState:
    """实盘交易状态管理类"""
    
    def __init__(self):
        # 账户配置
        self.account = '36'  # 交易账户号
        self.account_type = 'STOCK'  # 账户类型
        
        # 交易参数
        self.trade_amount = 10000  # 单笔买入金额
        
        # 均线参数配置
        self.line_m = 5      # M周期均线 (日线)
        self.line_2m = 20    # 2M周期均线 (日线)
        self.line_n = 1      # N周期均线 (分钟线)
        self.line_2n = 720   # 2N周期均线 (分钟线)
        self.line_3n = 10    # 3N周期均线 (分钟线)
        
        # 日线均线参数
        self.line_1 = 1      # 1天均线
        self.line_low = 1    # 低点均线
        self.line_5 = 4      # 5天均线
        self.line_10 = 10    # 10天均线
        self.line_20 = 20    # 20天均线
        
        # 订单管理
        self.waiting_dict = {}       # 等待委托字典 {股票代码: 委托信息}
        self.waiting_list = []       # 未查到委托列表
        self.all_order_ref_dict = {} # 所有委托引用字典 {委托备注: 时间戳}
        
        # 交易代码设置
        self.buy_code = 23 if self.account_type == 'STOCK' else 33
        self.sell_code = 24 if self.account_type == 'STOCK' else 34
        
        # 风险控制
        self.blacklist = []  # 当日黑名单
        
        # 数据获取参数
        self.k_count = 144      # 5分钟K线数量
        self.low_k_count = 1    # 最低K线数量要求

# ==================== 实盘配置管理 ====================

class LiveTradingConfig:
    """实盘交易配置类"""
    
    def __init__(self):
        # 股票池配置
        self.sector_name = "五十测试"
        
        # 手续费配置 [买入印花税, 卖出印花税, 开仓手续费, 平仓手续费, 平今手续费, 最小手续费]
        self.commission_list = [0, 0.001, 0.0002, 0.0002, 0, 5]
        
        # 交易时间控制
        self.trading_start_time = '092500'
        self.trading_end_time = '183000'
        self.morning_trade_time = '092900'
        self.morning_end_time = '103000'
        self.afternoon_start_time = '103000'
        
        # 风险控制参数
        self.min_trade_volume = 100     # 最小交易数量
        self.position_check_volume = 110 # 持仓检查数量
        self.sell_ratio = 0.95          # 卖出比例
        
        # 撤单控制参数
        self.cancel_wait_time = 30      # 撤单等待时间(秒)
        self.no_cancel_periods = [      # 不撤单时间段
            ('92000', '93100'),
            ('113000', '130000')
        ]

# ==================== 数据获取模块 ====================

class LiveDataProvider:
    """实盘数据提供者"""
    
    @staticmethod
    def get_realtime_market_data(context, stock_code, period='1d', count=30):
        """获取实时市场数据"""
        try:
            market_data = context.get_market_data_ex(
                ['close', 'low'], [stock_code], 
                period=period, count=count,
                dividend_type='front', fill_data=True, subscribe=True
            )
            
            if stock_code in market_data:
                data_dict = market_data[stock_code].to_dict('index')
                sorted_keys = sorted(data_dict.keys())
                close_list = [data_dict[i]['close'] for i in sorted_keys]
                low_list = [data_dict[i]['low'] for i in sorted_keys]
                return close_list, low_list
            
            return [], []
            
        except Exception as e:
            print(f"获取 {stock_code} 实时数据失败: {e}")
            return [], []
    
    @staticmethod
    def get_minute_data(context, stock_code, count=720):
        """获取分钟线数据"""
        try:
            market_data = context.get_market_data_ex(
                ['close', 'low'], [stock_code],
                period='1m', count=count,
                dividend_type='front', fill_data=True, subscribe=True
            )
            
            if stock_code in market_data:
                data_dict = market_data[stock_code].to_dict('index')
                sorted_keys = sorted(data_dict.keys())
                close_list = [data_dict[i]['close'] for i in sorted_keys]
                return close_list
                
            return []
            
        except Exception as e:
            print(f"获取 {stock_code} 分钟数据失败: {e}")
            return []
    
    @staticmethod
    def get_index_data(context, index_code='399001', count=70):
        """获取指数数据"""
        try:
            market_data = context.get_market_data_ex(
                ['close'], [index_code],
                period='1d', count=count,
                dividend_type='front', fill_data=True, subscribe=True
            )
            
            if index_code in market_data:
                data_dict = market_data[index_code].to_dict('index')
                sorted_keys = sorted(data_dict.keys())
                close_list = [data_dict[i]['close'] for i in sorted_keys]
                return close_list
                
            return []
            
        except Exception as e:
            print(f"获取指数 {index_code} 数据失败: {e}")
            return []
    
    @staticmethod
    def get_5min_data(context, stock_code, bar_date, count=144):
        """获取5分钟线数据"""
        try:
            local_data = context.get_local_data(
                stock_code, end_time=bar_date, 
                period='5m', divid_type='front', count=count
            )
            
            if local_data:
                sorted_keys = sorted(local_data.keys())
                high_list = [local_data[i]['high'] for i in sorted_keys]
                low_list = [local_data[i]['low'] for i in sorted_keys]
                return high_list, low_list
                
            return [], []
            
        except Exception as e:
            print(f"获取 {stock_code} 5分钟数据失败: {e}")
            return [], []
    
    @staticmethod
    def get_account_info(account, account_type):
        """获取账户信息"""
        try:
            account_data = get_trade_detail_data(account, account_type, 'account')
            if len(account_data) > 0:
                return account_data[0]
            return None
        except Exception as e:
            print(f"获取账户信息失败: {e}")
            return None
    
    @staticmethod
    def get_position_info(account, account_type):
        """获取持仓信息"""
        try:
            holdings = get_trade_detail_data(account, account_type, 'position')
            
            holdings_volume = {
                i.m_strInstrumentID + '.' + i.m_strExchangeID : i.m_nVolume 
                for i in holdings
            }
            holdings_can_use = {
                i.m_strInstrumentID + '.' + i.m_strExchangeID : i.m_nCanUseVolume 
                for i in holdings
            }
            
            return holdings_volume, holdings_can_use
            
        except Exception as e:
            print(f"获取持仓信息失败: {e}")
            return {}, {}

# ==================== 技术指标计算模块 ====================

class LiveTechnicalIndicators:
    """实盘技术指标计算"""
    
    @staticmethod
    def calculate_daily_indicators(close_list_m, close_list, low_list, state):
        """计算日线相关指标"""
        if len(close_list) < max(state.line_1, state.line_20) + 1:
            return None
            
        indicators = {}
        
        # 指数均线指标
        if len(close_list_m) >= state.line_m:
            indicators['current_line_m'] = np.mean(close_list_m[-state.line_m:])
            indicators['pre_line_m'] = np.mean(close_list_m[-state.line_m-1:-1])
        else:
            indicators['current_line_m'] = 0
            indicators['pre_line_m'] = 0
            
        if len(close_list_m) >= state.line_2m:
            indicators['current_line_2m'] = np.mean(close_list_m[-state.line_2m:])
            indicators['pre_line_2m'] = np.mean(close_list_m[-state.line_2m-1:-1])
        else:
            indicators['current_line_2m'] = 0
            indicators['pre_line_2m'] = 0
        
        # 个股日线指标
        indicators['current_line_low'] = np.mean(low_list[-state.line_low:])
        indicators['current_line_1'] = np.mean(close_list[-state.line_1:])
        indicators['current_line_5'] = np.mean(close_list[-state.line_5:])
        indicators['current_line_10'] = np.mean(close_list[-state.line_10:])
        indicators['current_line_20'] = np.mean(close_list[-state.line_20:])
        
        indicators['pre_line_low'] = np.mean(low_list[-state.line_low-1:-1])
        indicators['pre_line_1'] = np.mean(close_list[-state.line_1-1:-1])
        indicators['pre_line_5'] = np.mean(close_list[-state.line_5-1:-1])
        indicators['pre_line_10'] = np.mean(close_list[-state.line_10-1:-1])
        indicators['pre_line_20'] = np.mean(close_list[-state.line_20-1:-1])
        indicators['pre_line_20q'] = np.mean(close_list[-state.line_20-2:-1])
        
        return indicators
    
    @staticmethod
    def calculate_minute_indicators(close_list_n, state):
        """计算分钟线指标"""
        if len(close_list_n) < state.line_2n:
            return None
            
        indicators = {}
        indicators['current_line_n'] = np.mean(close_list_n[-state.line_n:])
        indicators['current_line_2n'] = np.mean(close_list_n[-state.line_2n:])
        indicators['current_line_3n'] = np.mean(close_list_n[-state.line_3n:])
        
        return indicators
    
    @staticmethod
    def calculate_price_analysis(high_list_k, low_list_k):
        """计算价格分析指标"""
        if len(high_list_k) > 1 and len(low_list_k) > 1:
            max_high = max(high_list_k)
            min_low = min(low_list_k)
            return max_high, min_low
        return 0, 0

# ==================== 信号生成模块 ====================

class LiveSignalGenerator:
    """实盘信号生成器"""
    
    @staticmethod
    def check_buy_conditions(indicators_daily, indicators_minute, price_analysis, 
                           available_cash, holdings_volume, holdings_can_use, 
                           stock_code, state, config, current_time):
        """检查买入条件"""
        
        # 基础检查
        if (current_time <= config.morning_trade_time or 
            stock_code in state.blacklist or
            state.trade_amount >= available_cash or
            holdings_volume.get(stock_code, 0) != 0):
            return None
        
        volume = int(state.trade_amount / indicators_daily['current_line_1'] / 100) * 100
        if volume < config.min_trade_volume:
            return None
        
        # 买入条件1: 均线突破 + 趋势向上
        if (indicators_daily['pre_line_5'] < indicators_daily['pre_line_20'] * 1.06 and
            indicators_daily['current_line_5'] > indicators_daily['pre_line_5'] and
            indicators_daily['current_line_1'] < indicators_daily['pre_line_1'] * 1.03 and
            indicators_daily['current_line_1'] < indicators_daily['pre_line_10'] * 1.03):
            
            return {
                'type': 'buy',
                'volume': volume,
                'reason': '随波逐流买入信号',
                'condition': '均线突破'
            }
        
        return None
    
    @staticmethod
    def check_sell_conditions(indicators_daily, indicators_minute, price_analysis,
                            holdings_volume, holdings_can_use, stock_code, 
                            state, config, current_time):
        """检查卖出条件"""
        
        holding_volume = holdings_can_use.get(stock_code, 0)
        if holding_volume <= config.position_check_volume:
            return None
        
        max_high, min_low = price_analysis
        sell_volume = int(holding_volume * config.sell_ratio // 100 * 100)
        
        # 早盘卖出条件
        if current_time < config.morning_end_time:
            if indicators_daily['current_line_1'] < indicators_daily['pre_line_1'] * 0.99:
                if (indicators_daily['pre_line_5'] > indicators_daily['pre_line_10'] and 
                    indicators_daily['current_line_1'] < indicators_daily['pre_line_10']):
                    return {
                        'type': 'sell',
                        'volume': sell_volume,
                        'reason': '早盘技术卖出',
                        'condition': '均线跌破'
                    }
                elif (indicators_daily['pre_line_5'] < indicators_daily['pre_line_10'] and
                      indicators_daily['current_line_1'] < indicators_daily['pre_line_5']):
                    return {
                        'type': 'sell',
                        'volume': sell_volume,
                        'reason': '早盘趋势卖出',
                        'condition': '趋势转弱'
                    }
        
        # 盘中卖出条件
        elif current_time > config.morning_end_time:
            if (indicators_daily['current_line_1'] < indicators_daily['pre_line_1'] and
                indicators_daily['pre_line_5'] < indicators_daily['pre_line_20'] * 1.06):
                
                if (indicators_daily['pre_line_5'] > indicators_daily['pre_line_10'] and
                    indicators_daily['current_line_1'] < indicators_daily['pre_line_10']):
                    return {
                        'type': 'sell',
                        'volume': sell_volume,
                        'reason': '盘中技术卖出',
                        'condition': '均线支撑失效'
                    }
                elif (indicators_daily['pre_line_5'] < indicators_daily['pre_line_10'] and
                      indicators_daily['current_line_1'] < indicators_daily['pre_line_5']):
                    return {
                        'type': 'sell',
                        'volume': sell_volume,
                        'reason': '盘中趋势卖出',
                        'condition': '趋势确认下行'
                    }
        
        # 高位获利了结条件
        if (current_time < config.morning_end_time and
            indicators_daily['pre_line_5'] > indicators_daily['pre_line_20'] * 1.06 and
            indicators_daily['current_line_1'] < indicators_daily['pre_line_1'] * 0.99):
            
            if indicators_daily['current_line_1'] < max_high * 0.97:
                return {
                    'type': 'sell',
                    'volume': sell_volume,
                    'reason': '高位获利了结',
                    'condition': '高位回调'
                }
        
        elif (current_time > config.morning_end_time and
              indicators_daily['pre_line_5'] > indicators_daily['pre_line_20'] * 1.06 and
              indicators_daily['current_line_1'] < indicators_daily['pre_line_1']):
            
            if indicators_daily['current_line_1'] < max_high * 0.97:
                return {
                    'type': 'sell',
                    'volume': sell_volume,
                    'reason': '盘中获利了结',
                    'condition': '高位回调确认'
                }
        
        return None

# ==================== 订单管理模块 ====================

class OrderManager:
    """订单管理器"""
    
    @staticmethod
    def execute_buy_order(context, stock_code, volume, reason, state, config):
        """执行买入订单"""
        try:
            if stock_code in state.waiting_dict:
                return False
                
            msg = f"0530随波逐流 {stock_code} 买入 {volume}股"
            passorder(state.buy_code, 1101, state.account, stock_code, 
                     14, -1, volume, '0530随波逐流', 1, msg, context)
            
            print(msg)
            state.waiting_dict[stock_code] = msg
            state.all_order_ref_dict[msg] = time.time()
            return True
            
        except Exception as e:
            print(f"买入订单执行失败 {stock_code}: {e}")
            return False
    
    @staticmethod
    def execute_sell_order(context, stock_code, volume, reason, state, config):
        """执行卖出订单"""
        try:
            if stock_code in state.waiting_dict:
                return False
                
            msg = f"0530随波逐流 {stock_code} 卖出股票"
            passorder(state.sell_code, 1101, state.account, stock_code,
                     14, -1, volume, '0530随波逐流', 1, msg, context)
            
            print(msg)
            state.waiting_dict[stock_code] = msg
            state.all_order_ref_dict[msg] = time.time()
            state.blacklist.append(stock_code)
            return True
            
        except Exception as e:
            print(f"卖出订单执行失败 {stock_code}: {e}")
            return False
    
    @staticmethod
    def refresh_waiting_dict(state):
        """刷新等待委托字典"""
        try:
            order_list = get_trade_detail_data(state.account, 'stock', 'order', '0530随波逐流')
            ref_dict = {i.m_strRemark : int(i.m_nOrderStatus) for i in order_list}
            
            del_list = []
            for stk in state.waiting_dict:
                if (state.waiting_dict[stk] in ref_dict and 
                    ref_dict[state.waiting_dict[stk]] in [56, 53, 54]):  # 已成交/部撤/已撤
                    
                    print(f'查到投资备注 {state.waiting_dict[stk]}，状态{ref_dict[state.waiting_dict[stk]]} 从等待字典中删除')
                    del_list.append(stk)
                elif (state.waiting_dict[stk] in ref_dict and 
                      ref_dict[state.waiting_dict[stk]] == 57):  # 废单
                    print(f"投资备注为{state.waiting_dict[stk]}的委托状态为废单 停止等待")
                    del_list.append(stk)
            
            for stk in del_list:
                del state.waiting_dict[stk]
                
        except Exception as e:
            print(f"刷新委托字典失败: {e}")
    
    @staticmethod
    def check_waiting_orders(state):
        """检查未查到的委托"""
        if state.waiting_list:
            try:
                found_list = []
                orders = get_trade_detail_data(state.account, state.account_type, 'order')
                for order in orders:
                    if order.m_strRemark in state.waiting_list:
                        found_list.append(order.m_strRemark)
                state.waiting_list = [i for i in state.waiting_list if i not in found_list]
                
                if state.waiting_list:
                    print(f"当前有未查到委托 {state.waiting_list} 暂停后续报单")
                    return False
                    
            except Exception as e:
                print(f"检查委托失败: {e}")
                return False
        
        return True

# ==================== 撤单管理模块 ====================

class CancelManager:
    """撤单管理器"""
    
    @staticmethod
    def auto_cancel_orders(state, config):
        """自动撤单管理"""
        try:
            market_time = get_market_time("SH")
            
            # 检查是否在不撤单时间段
            for start_time, end_time in config.no_cancel_periods:
                if int(start_time) <= market_time <= int(end_time):
                    return
            
            # 查询委托信息
            order_list = get_trade_detail_data(state.account, 'stock', 'order', '0530随波逐流')
            
            for order in order_list:
                # 检查是否为本策略委托
                if order.m_strRemark not in state.all_order_ref_dict:
                    continue
                
                # 检查等待时间
                if time.time() - state.all_order_ref_dict[order.m_strRemark] < config.cancel_wait_time:
                    continue
                
                # 检查委托状态
                if order.m_nOrderStatus in [48, 49, 50, 51, 52, 55, 86, 255]:
                    stock_code = order.m_strInstrumentID + '.' + order.m_strExchangeID
                    
                    if (order.m_strRemark in state.all_order_ref_dict and 
                        stock_code in state.waiting_dict):
                        
                        order_sys_id = order.m_strOrderSysID
                        order_info = get_value_by_order_id(order_sys_id, state.account, 'stock', 'order')
                        
                        if ("买" in order_info.m_strOptName and 
                            time.time() - state.all_order_ref_dict[order.m_strRemark] >= config.cancel_wait_time):
                            print(f'撤买单 投资备注为： {order_info.m_strRemark}')
                            cancel(order_sys_id, state.account, 'stock', None)
                            
                        elif ("卖" in order_info.m_strOptName and
                              time.time() - state.all_order_ref_dict[order.m_strRemark] >= config.cancel_wait_time):
                            print(f'撤卖单 投资备注为： {order_info.m_strRemark}')
                            cancel(order_sys_id, state.account, 'stock', None)
                            
        except Exception as e:
            print(f"自动撤单失败: {e}")

# ==================== 主框架类 ====================

class LiveTradingFramework:
    """实盘交易框架主类"""
    
    def __init__(self):
        self.state = LiveTradingState()
        self.config = LiveTradingConfig()
        self.data_provider = LiveDataProvider()
        self.indicators = LiveTechnicalIndicators()
        self.signal_generator = LiveSignalGenerator()
        self.order_manager = OrderManager()
        self.cancel_manager = CancelManager()
    
    def setup_trading_environment(self, context):
        """设置交易环境"""
        try:
            # 获取股票池
            context.trade_code_list = context.get_stock_list_in_sector(self.config.sector_name)
            print(f"股票池: {context.trade_code_list}")
            
            # 设置手续费
            context.set_commission(0, self.config.commission_list)
            
            print('实盘交易框架初始化完成')
            
        except Exception as e:
            print(f"交易环境设置失败: {e}")
    
    def process_single_stock(self, context, stock_code, current_time):
        """处理单个股票交易逻辑"""
        try:
            # 获取各种市场数据
            close_list, low_list = self.data_provider.get_realtime_market_data(
                context, stock_code, '1d', 30
            )
            close_list_n = self.data_provider.get_minute_data(context, stock_code, 720)
            close_list_m = self.data_provider.get_index_data(context, '399001', 70)
            
            if len(close_list) < max(self.state.line_1, self.state.line_20) + 1:
                print(f'{stock_code}行情长度不足(新上市或最近有停牌) 跳过运行')
                return
            
            # 获取5分钟数据用于价格分析
            bar_date = timetag_to_datetime(context.get_bar_timetag(context.barpos), '%Y%m%d%H%M%S')
            high_list_k, low_list_k = self.data_provider.get_5min_data(
                context, stock_code, bar_date, self.state.k_count
            )
            
            # 计算技术指标
            indicators_daily = self.indicators.calculate_daily_indicators(
                close_list_m, close_list, low_list, self.state
            )
            indicators_minute = self.indicators.calculate_minute_indicators(
                close_list_n, self.state
            )
            price_analysis = self.indicators.calculate_price_analysis(high_list_k, low_list_k)
            
            if not indicators_daily or not indicators_minute:
                return
            
            # 获取账户和持仓信息
            account = self.data_provider.get_account_info(self.state.account, self.state.account_type)
            if not account:
                print(f'账号{self.state.account} 未登录 请检查')
                return
            
            available_cash = int(account.m_dAvailable)
            holdings_volume, holdings_can_use = self.data_provider.get_position_info(
                self.state.account, self.state.account_type
            )
            
            # 检查买入条件
            buy_signal = self.signal_generator.check_buy_conditions(
                indicators_daily, indicators_minute, price_analysis,
                available_cash, holdings_volume, holdings_can_use,
                stock_code, self.state, self.config, current_time
            )
            
            if buy_signal:
                success = self.order_manager.execute_buy_order(
                    context, stock_code, buy_signal['volume'], 
                    buy_signal['reason'], self.state, self.config
                )
                if success:
                    print(f"执行买入: {buy_signal}")
            
            # 检查卖出条件
            sell_signal = self.signal_generator.check_sell_conditions(
                indicators_daily, indicators_minute, price_analysis,
                holdings_volume, holdings_can_use, stock_code,
                self.state, self.config, current_time
            )
            
            if sell_signal:
                success = self.order_manager.execute_sell_order(
                    context, stock_code, sell_signal['volume'],
                    sell_signal['reason'], self.state, self.config
                )
                if success:
                    print(f"执行卖出: {sell_signal}")
                    
        except Exception as e:
            print(f"处理股票 {stock_code} 时发生错误: {e}")

# ==================== QMT接口函数 ====================

# 全局框架实例
framework = LiveTradingFramework()

def init(ContextInfo):
    """QMT框架初始化函数"""
    framework.setup_trading_environment(ContextInfo)

def handlebar(ContextInfo):
    """QMT框架主处理函数 - 实盘逐K线调用"""
    try:
        # 检查是否为最后一根K线
        if not ContextInfo.is_last_bar():
            return
        
        # 获取当前时间
        now = datetime.datetime.now()
        current_time = now.strftime('%H%M%S')
        
        # 跳过非交易时间
        if (current_time < framework.config.trading_start_time or 
            current_time > framework.config.trading_end_time):
            print('----------------非交易时间---跳过--------------')
            return
        
        # 刷新委托状态
        if len(framework.state.waiting_dict) > 0:
            framework.order_manager.refresh_waiting_dict(framework.state)
        
        # 检查未查到的委托
        if not framework.order_manager.check_waiting_orders(framework.state):
            return
        
        # 处理每个股票
        for stock_code in ContextInfo.trade_code_list:
            framework.process_single_stock(ContextInfo, stock_code, current_time)
        
        # 执行自动撤单
        framework.cancel_manager.auto_cancel_orders(framework.state, framework.config)
        
    except Exception as e:
        print(f"handlebar执行失败: {e}")

# ==================== 使用说明 ====================
"""
使用方法:
1. 将此文件放入QMT策略目录
2. 配置正确的交易账户信息
3. 在QMT界面启动实盘模式
4. 根据需要修改LiveTradingState和LiveTradingConfig中的参数
5. 监控交易日志和委托状态

重要提醒:
- 确保账户已正确登录
- 实盘交易有风险，请谨慎使用
- 建议先在模拟账户中测试
- 定期检查委托状态和持仓情况
- 关注风险控制参数设置

参数说明:
- account: 交易账户号
- trade_amount: 单笔交易金额
- 各line_参数: 均线周期设置
- commission_list: 手续费设置
- 时间控制参数: 交易时间窗口设置

注意事项:
- 实盘模式需要实时行情订阅
- 委托管理是实盘的核心功能
- 风险控制参数需要根据实际情况调整
- 建议设置合理的资金管理比例
"""

# -*- coding: gbk -*-
"""
QMT量化交易回测框架
基于均线策略和价格百分位的量化交易回测系统

作者: AI Assistant
版本: 1.0
创建时间: 2025-01-06

功能特点:
1. 模块化的参数配置管理
2. 清晰的技术指标计算
3. 分离的买卖信号逻辑
4. 完整的回测执行框架
5. 支持多股票池交易

依赖的QMT框架函数:
- C.get_stock_list_in_sector()
- C.set_universe()
- C.get_universe()
- C.set_commission()
- C.get_bar_timetag()
- C.get_local_data()
- timetag_to_datetime()
- get_trade_detail_data()
- passorder()
- C.draw_text()
"""

import pandas as pd
import numpy as np
import datetime
import talib

# ==================== 全局配置管理 ====================

class BacktestConfig:
    """回测配置类 - 统一管理所有参数"""
    
    def __init__(self):
        # 基础设置
        self.sector_name = "五十测试"  # 股票池板块名称
        self.account_id = '1111'      # 回测账号ID
        
        # 回测时间设置
        self.start_time = '2025-01-01 00:00:00'
        self.end_time = '2025-12-31 15:00:00'
        
        # 交易参数
        self.trade_amount = 10000     # 单笔买入金额
        
        # 均线周期参数 (基于5分钟K线)
        self.line_n = 1               # 超短期均线: 1 * 12 * 0.33 ≈ 4 (1小时)
        self.line_1 = 1 * 12 * 4      # 短期均线: 48 (4小时)  
        self.line_5 = 5 * 12 * 4      # 中期均线: 240 (5天)
        self.line_10 = 9 * 12 * 4     # 长期均线: 432 (9天)
        self.line_20 = 18 * 12 * 4    # 超长期均线: 864 (18天)
        
        # 数据获取参数
        self.history_count = 865      # 历史数据获取数量
        self.percentile_count = 120   # 价格百分位计算周期
        
        # 交易时间控制
        self.trade_start_time = '09:30'
        self.morning_end_time = '10:30'
        self.afternoon_start_time = '13:30'
        
        # 手续费设置 [买入印花税, 卖出印花税, 开仓手续费, 平仓手续费, 平今手续费, 最小手续费]
        self.commission_list = [0, 0.00005, 0.00015, 0.00015, 0, 3]
        
        # 风险控制参数
        self.max_loss_rate = -0.02    # 最大亏损比例
        self.profit_protect_multiplier = [1.01, 1.03, 1.08, 1.15]  # 止盈保护倍数

# ==================== 数据获取模块 ====================

class BacktestDataProvider:
    """回测数据提供者 - 封装所有数据获取逻辑"""
    
    @staticmethod
    def get_market_data(context, stock_code, end_time, period='5m', count=865):
        """获取历史市场数据"""
        try:
            local_data = context.get_local_data(
                stock_code, 
                end_time=end_time, 
                period=period, 
                divid_type='front', 
                count=count
            )
            return local_data
        except Exception as e:
            print(f"获取 {stock_code} 市场数据失败: {e}")
            return {}
    
    @staticmethod
    def get_account_info(account_id):
        """获取账户信息"""
        try:
            account = get_trade_detail_data(account_id, 'stock', 'account')
            if len(account) > 0:
                return account[0]
            return None
        except Exception as e:
            print(f"获取账户信息失败: {e}")
            return None
    
    @staticmethod
    def get_position_info(account_id):
        """获取持仓信息"""
        try:
            holdings = get_trade_detail_data(account_id, 'stock', 'position')
            # 转换为字典格式便于查询
            holdings_can_use = {
                i.m_strInstrumentID + '.' + i.m_strExchangeID : i.m_nCanUseVolume 
                for i in holdings
            }
            holdings_volume = {
                i.m_strInstrumentID + '.' + i.m_strExchangeID : i.m_nVolume 
                for i in holdings
            }
            holdings_rate = {
                i.m_strInstrumentID + '.' + i.m_strExchangeID : i.m_dProfitRate 
                for i in holdings
            }
            return holdings_can_use, holdings_volume, holdings_rate
        except Exception as e:
            print(f"获取持仓信息失败: {e}")
            return {}, {}, {}

# ==================== 技术指标计算模块 ====================

class TechnicalIndicators:
    """技术指标计算类"""
    
    @staticmethod
    def calculate_moving_averages(close_list, config):
        """计算各周期移动平均线"""
        if len(close_list) < max(config.line_1, config.line_20) + 1:
            return None
            
        indicators = {}
        
        # 当前周期均线
        indicators['current_line_n'] = np.mean(close_list[-config.line_n:]) if len(close_list) >= config.line_n else 0
        indicators['current_line_1'] = np.mean(close_list[-config.line_1:]) if len(close_list) >= config.line_1 else 0
        indicators['current_line_5'] = np.mean(close_list[-config.line_5:]) if len(close_list) >= config.line_5 else 0
        indicators['current_line_10'] = np.mean(close_list[-config.line_10:]) if len(close_list) >= config.line_10 else 0
        indicators['current_line_20'] = np.mean(close_list[-config.line_20:]) if len(close_list) >= config.line_20 else 0
        
        # 前一周期均线
        indicators['pre_line_1'] = np.mean(close_list[-config.line_1-1:-1]) if len(close_list) >= config.line_1+1 else 0
        indicators['pre_line_5'] = np.mean(close_list[-config.line_5-1:-1]) if len(close_list) >= config.line_5+1 else 0
        indicators['pre_line_10'] = np.mean(close_list[-config.line_10-1:-1]) if len(close_list) >= config.line_10+1 else 0
        indicators['pre_line_20'] = np.mean(close_list[-config.line_20-1:-1]) if len(close_list) >= config.line_20+1 else 0
        
        return indicators
    
    @staticmethod
    def calculate_price_percentile(high_list, low_list, current_price):
        """计算价格百分位"""
        if not high_list or not low_list:
            return 0, 0, 0
            
        max_high = max(high_list)
        min_low = min(low_list)
        
        if max_high == min_low:
            return 50, 100, max_high  # 避免除零错误
            
        price_range = max_high - min_low
        price_position = current_price - min_low
        percentile = (price_position / price_range) * 100
        low_high_ratio = (min_low / max_high) * 100
        
        return percentile, low_high_ratio, max_high

# ==================== 交易信号生成模块 ====================

class SignalGenerator:
    """交易信号生成器"""
    
    @staticmethod
    def generate_buy_signals(indicators, percentile_data, current_time, config):
        """生成买入信号"""
        signals = []
        
        current_line_n = indicators['current_line_n']
        pre_line_1 = indicators['pre_line_1']
        pre_line_10 = indicators['pre_line_10']
        pre_line_20 = indicators['pre_line_20']
        
        percentile, _, _ = percentile_data
        
        # 检查交易时间
        if not TimeUtils.is_trading_time(current_time, config.trade_start_time):
            return signals
        
        # 买入信号1: 短期均线突破长期均线
        if current_line_n > pre_line_10:
            signals.append({
                'type': 'buy',
                'reason': '条件1: 短期均线突破长期均线',
                'strength': 'medium'
            })
        
        # 买入信号2: 价格百分位合适且均线关系良好
        elif percentile > 50 and current_line_n < pre_line_10 * 1.1:
            signals.append({
                'type': 'buy', 
                'reason': '条件2: 价格位置适中且趋势向上',
                'strength': 'low'
            })
            
        return signals
    
    @staticmethod
    def generate_sell_signals(indicators, percentile_data, holding_info, config):
        """生成卖出信号"""
        signals = []
        
        current_line_n = indicators['current_line_n']
        pre_line_1 = indicators['pre_line_1']
        pre_line_5 = indicators['pre_line_5']
        pre_line_10 = indicators['pre_line_10']
        pre_line_20 = indicators['pre_line_20']
        
        _, _, max_high = percentile_data
        holding_rate = holding_info.get('profit_rate', 0)
        
        # 止损信号: 亏损超过2%且短期均线跌破
        if holding_rate < config.max_loss_rate and current_line_n < pre_line_1:
            signals.append({
                'type': 'sell',
                'reason': f'止损: 亏损{holding_rate:.2%}且趋势转弱',
                'strength': 'high',
                'priority': 1
            })
            return signals  # 止损优先级最高，直接返回
        
        # 技术止盈信号组
        if max_high > pre_line_5 and current_line_n < pre_line_5 and pre_line_5 < pre_line_10:
            signals.append({
                'type': 'sell',
                'reason': '技术止盈: 5日线承压',
                'strength': 'medium',
                'priority': 2
            })
        elif max_high > pre_line_10 * 1.01 and current_line_n < pre_line_10:
            signals.append({
                'type': 'sell',
                'reason': '技术止盈: 10日线承压',
                'strength': 'medium',
                'priority': 2
            })
        elif max_high > pre_line_20 * 1.01 and current_line_n < pre_line_20:
            signals.append({
                'type': 'sell',
                'reason': '技术止盈: 20日线承压',
                'strength': 'medium',
                'priority': 2
            })
        elif max_high > pre_line_20 * 1.08 and current_line_n < pre_line_5:
            signals.append({
                'type': 'sell',
                'reason': '技术止盈: 高位回调',
                'strength': 'high',
                'priority': 2
            })
        elif max_high > pre_line_20 * 1.15 and current_line_n < max_high * 0.96:
            signals.append({
                'type': 'sell',
                'reason': '技术止盈: 大幅回撤',
                'strength': 'high',
                'priority': 1
            })
            
        return signals

# ==================== 订单执行模块 ====================

class OrderExecutor:
    """订单执行器 - 回测版本"""
    
    @staticmethod
    def execute_buy_order(context, stock_code, amount, current_price, reason, config):
        """执行买入订单"""
        try:
            volume = int(amount / current_price / 100) * 100  # 向下取整到100的整数倍
            
            if volume >= 100:
                passorder(23, 1101, config.account_id, stock_code, 14, -1, volume, 1, context)
                print(f"买入 {stock_code}: {volume}股, 价格: {current_price:.2f}, 原因: {reason}")
                context.draw_text(1, 1, '开')
                return True
            else:
                print(f"买入数量不足100股，跳过: {volume}")
                return False
                
        except Exception as e:
            print(f"买入订单执行失败 {stock_code}: {e}")
            return False
    
    @staticmethod  
    def execute_sell_order(context, stock_code, volume, current_price, reason, config):
        """执行卖出订单"""
        try:
            if volume > 0:
                passorder(24, 1101, config.account_id, stock_code, 14, -1, volume, 1, context)
                print(f"卖出 {stock_code}: {volume}股, 价格: {current_price:.2f}, 原因: {reason}")
                context.draw_text(1, 1, '平')
                return True
            return False
            
        except Exception as e:
            print(f"卖出订单执行失败 {stock_code}: {e}")
            return False

# ==================== 工具函数模块 ====================

class TimeUtils:
    """时间相关工具函数"""
    
    @staticmethod
    def is_trading_time(current_time_str, start_time_str):
        """判断是否在交易时间内"""
        try:
            start_hour = int(start_time_str.split(':')[0])
            start_minute = int(start_time_str.split(':')[1])
            
            current_hour = int(current_time_str[:2])
            current_minute = int(current_time_str[2:])
            
            if current_hour > start_hour:
                return True
            elif current_hour == start_hour:
                return current_minute >= start_minute
            else:
                return False
                
        except Exception as e:
            print(f"时间比较失败: {e}")
            return False
    
    @staticmethod
    def is_market_close_time(current_time_str):
        """判断是否为收盘时间"""
        hour = int(current_time_str[:2])
        return hour == 15

# ==================== 主框架类 ====================

class BacktestFramework:
    """回测框架主类"""
    
    def __init__(self):
        self.config = BacktestConfig()
        self.data_provider = BacktestDataProvider()
        self.indicators = TechnicalIndicators()
        self.signal_generator = SignalGenerator()
        self.order_executor = OrderExecutor()
        
        # 状态管理
        self.blacklist = []  # 当日不再交易的股票列表
    
    def setup_trading_environment(self, context):
        """设置交易环境"""
        try:
            # 获取股票池
            context.trade_code_list = context.get_stock_list_in_sector(self.config.sector_name)
            context.set_universe(context.trade_code_list)
            
            # 设置手续费
            context.set_commission(0, self.config.commission_list)
            
            # 设置回测时间
            context.start = self.config.start_time
            context.end = self.config.end_time
            context.accountid = self.config.account_id
            
            print(f"交易环境设置完成, 股票池: {context.trade_code_list}")
            print('回测框架初始化完成')
            
        except Exception as e:
            print(f"交易环境设置失败: {e}")
    
    def process_single_stock(self, context, stock_code, bar_time):
        """处理单个股票的交易逻辑"""
        try:
            # 获取历史数据
            local_data = self.data_provider.get_market_data(
                context, stock_code, bar_time, '5m', self.config.history_count
            )
            
            if not local_data:
                print(f"{bar_time} {stock_code} 行情不足，跳过")
                return
            
            # 数据处理
            sorted_keys = sorted(local_data.keys())
            close_list = [local_data[i]['close'] for i in sorted_keys]
            
            if len(close_list) < max(self.config.line_1, self.config.line_20) + 1:
                print(f"{bar_time} {stock_code} 历史数据不足，跳过")
                return
            
            # 计算技术指标
            indicators = self.indicators.calculate_moving_averages(close_list, self.config)
            if not indicators:
                return
            
            # 获取价格百分位数据
            percentile_data_raw = self.data_provider.get_market_data(
                context, stock_code, bar_time, '5m', self.config.percentile_count
            )
            percentile_data = (50, 100, close_list[-1])  # 默认值
            if percentile_data_raw:
                sorted_keys_p = sorted(percentile_data_raw.keys())
                high_list_p = [percentile_data_raw[i]['high'] for i in sorted_keys_p]
                low_list_p = [percentile_data_raw[i]['low'] for i in sorted_keys_p]
                percentile_data = self.indicators.calculate_price_percentile(
                    high_list_p, low_list_p, close_list[-1]
                )
            
            # 获取账户和持仓信息
            account = self.data_provider.get_account_info(self.config.account_id)
            holdings_can_use, holdings_volume, holdings_rate = self.data_provider.get_position_info(self.config.account_id)
            
            if not account:
                print("无法获取账户信息")
                return
            
            available_cash = int(account.m_dAvailable)
            holding_volume = holdings_can_use.get(stock_code, 0)
            holding_total = holdings_volume.get(stock_code, 0)
            profit_rate = holdings_rate.get(stock_code, 0)
            
            current_time = bar_time[8:12]  # 提取HHMM格式时间
            
            # 买入逻辑处理
            if (stock_code not in self.blacklist and 
                stock_code not in holdings_volume and 
                holding_total == 0 and
                available_cash >= self.config.trade_amount):
                
                buy_signals = self.signal_generator.generate_buy_signals(
                    indicators, percentile_data, current_time, self.config
                )
                
                for signal in buy_signals:
                    if signal['type'] == 'buy':
                        success = self.order_executor.execute_buy_order(
                            context, stock_code, self.config.trade_amount, 
                            close_list[-1], signal['reason'], self.config
                        )
                        if success:
                            break  # 一次只执行一个买入信号
            
            # 卖出逻辑处理  
            elif (stock_code not in self.blacklist and holding_volume > 0):
                holding_info = {'profit_rate': profit_rate}
                sell_signals = self.signal_generator.generate_sell_signals(
                    indicators, percentile_data, holding_info, self.config
                )
                
                # 按优先级排序执行
                sell_signals.sort(key=lambda x: x.get('priority', 3))
                
                for signal in sell_signals:
                    if signal['type'] == 'sell':
                        success = self.order_executor.execute_sell_order(
                            context, stock_code, holding_volume,
                            close_list[-1], signal['reason'], self.config
                        )
                        if success:
                            self.blacklist.append(stock_code)  # 添加到黑名单
                            break  # 一次只执行一个卖出信号
                            
        except Exception as e:
            print(f"处理股票 {stock_code} 时发生错误: {e}")

# ==================== QMT接口函数 ====================

# 全局框架实例
framework = BacktestFramework()

def init(ContextInfo):
    """QMT框架初始化函数"""
    framework.setup_trading_environment(ContextInfo)

def handlebar(ContextInfo):
    """QMT框架主处理函数 - 逐K线调用"""
    try:
        # 获取当前时间
        bar_date = timetag_to_datetime(ContextInfo.get_bar_timetag(ContextInfo.barpos), '%Y%m%d%H%M%S')
        print(f"开始处理K线: {bar_date}")
        
        # 处理每个股票
        for stock_code in ContextInfo.trade_code_list:
            print(f"处理股票: {stock_code}")
            framework.process_single_stock(ContextInfo, stock_code, bar_date)
        
        # 收盘时清空黑名单
        current_time = bar_date[8:12]
        if TimeUtils.is_market_close_time(current_time):
            framework.blacklist = []
            print("收盘时间，清空黑名单")
            
    except Exception as e:
        print(f"handlebar执行失败: {e}")

# ==================== 使用说明 ====================
"""
使用方法:
1. 将此文件放入QMT策略目录
2. 在QMT界面选择副图模式执行回测
3. 根据需要修改BacktestConfig类中的参数
4. 观察回测结果和绘图标记

参数说明:
- sector_name: 股票池板块名称
- trade_amount: 单笔交易金额
- line_*: 各均线周期参数
- max_loss_rate: 最大允许亏损比例
- commission_list: 手续费设置

注意事项:
- 确保QMT本地已下载足够的历史数据
- 回测必须以副图模式执行
- 监控控制台输出以了解交易逻辑
"""

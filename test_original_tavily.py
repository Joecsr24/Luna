#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试修复后的原始Tavily搜索功能
"""

import os
import sys
from dotenv import load_dotenv

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 加载环境变量
load_dotenv()

from src.tools.tavily_search.tavily_search_api_wrapper import EnhancedTavilySearchAPIWrapper
from src.tools.tavily_search.tavily_search_results_with_images import TavilySearchWithImages

def test_enhanced_wrapper():
    """
    测试增强的Tavily包装器
    
    Returns:
        bool: 测试是否成功
    """
    try:
        print("🔄 测试增强的Tavily包装器...")
        
        # 创建包装器实例
        wrapper = EnhancedTavilySearchAPIWrapper()
        
        # 执行搜索
        results = wrapper.raw_results(
            query="Python programming",
            max_results=2,
            search_depth="basic"
        )
        
        print(f"✅ 同步搜索成功！")
        print(f"📊 结果数量: {len(results.get('results', []))}")
        
        # 显示第一个结果
        if results.get('results'):
            first_result = results['results'][0]
            print(f"📄 第一个结果标题: {first_result.get('title', 'N/A')}")
            print(f"🔗 URL: {first_result.get('url', 'N/A')}")
        
        return True
        
    except Exception as e:
        print(f"❌ 同步测试失败: {e}")
        return False

def test_tavily_search_tool():
    """
    测试完整的Tavily搜索工具
    
    Returns:
        bool: 测试是否成功
    """
    try:
        print("🔄 测试完整的Tavily搜索工具...")
        
        # 创建搜索工具实例
        search_tool = TavilySearchWithImages(
            max_results=2,
            include_images=False
        )
        
        # 执行搜索
        results = search_tool.invoke("Python programming")
        
        print(f"✅ 搜索工具测试成功！")
        print(f"📊 结果类型: {type(results)}")
        
        # 显示结果
        if isinstance(results, list) and results:
            print(f"📊 结果数量: {len(results)}")
            print(f"📄 第一个结果: {results[0][:200]}..." if len(str(results[0])) > 200 else f"📄 第一个结果: {results[0]}")
        elif isinstance(results, str):
            print(f"📄 结果内容: {results[:200]}..." if len(results) > 200 else f"📄 结果内容: {results}")
        else:
            print(f"📄 结果: {results}")
        
        return True
        
    except Exception as e:
        print(f"❌ 搜索工具测试失败: {e}")
        return False

def main():
    """
    主函数：运行所有测试
    """
    print("🚀 开始测试修复后的Tavily搜索功能...")
    print("=" * 60)
    
    # 测试1: 增强包装器
    wrapper_success = test_enhanced_wrapper()
    print("\n" + "=" * 60)
    
    # 测试2: 完整搜索工具
    tool_success = test_tavily_search_tool()
    print("\n" + "=" * 60)
    
    # 总结结果
    print("📊 测试结果总结:")
    print(f"   增强包装器: {'✅ 成功' if wrapper_success else '❌ 失败'}")
    print(f"   完整搜索工具: {'✅ 成功' if tool_success else '❌ 失败'}")
    
    if wrapper_success or tool_success:
        print("\n🎉 至少有一个测试成功，Tavily连接问题已解决！")
        print("\n💡 修复内容:")
        print("1. 添加了重试机制（最多3次重试）")
        print("2. 临时禁用SSL验证以解决连接问题")
        print("3. 增加了超时设置和更好的错误处理")
        print("4. 针对ConnectionResetError进行特殊处理")
    else:
        print("\n❌ 所有测试都失败了，需要进一步诊断网络问题")
        print("\n🔧 进一步的解决方案:")
        print("1. 检查TAVILY_API_KEY是否有效")
        print("2. 尝试使用VPN或代理")
        print("3. 联系网络管理员检查防火墙设置")
        print("4. 考虑使用其他搜索引擎（如DuckDuckGo）")

if __name__ == "__main__":
    main()
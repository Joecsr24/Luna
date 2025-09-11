#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试Tavily API连接的脚本
用于诊断和解决连接问题
"""

import os
import json
import asyncio
import aiohttp
import requests
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

def test_sync_connection():
    """
    测试同步连接到Tavily API
    
    Returns:
        bool: 连接是否成功
    """
    api_key = os.getenv('TAVILY_API_KEY')
    if not api_key:
        print("❌ 错误: 未找到TAVILY_API_KEY环境变量")
        return False
    
    print(f"🔑 使用API密钥: {api_key[:10]}...")
    
    params = {
        "api_key": api_key,
        "query": "test query",
        "max_results": 1,
        "search_depth": "basic"
    }
    
    try:
        print("🔄 正在测试同步连接...")
        response = requests.post(
            "https://api.tavily.com/search",
            json=params,
            timeout=30
        )
        
        print(f"📊 响应状态码: {response.status_code}")
        print(f"📋 响应头: {dict(response.headers)}")
        
        if response.status_code == 200:
            try:
                result = response.json()
                print("✅ 同步连接成功!")
                print(f"📄 响应数据: {json.dumps(result, indent=2, ensure_ascii=False)[:500]}...")
                return True
            except json.JSONDecodeError as e:
                print(f"❌ JSON解析错误: {e}")
                print(f"📝 原始响应: {response.text[:500]}...")
                return False
        else:
            print(f"❌ API请求失败: {response.status_code} - {response.text}")
            return False
            
    except requests.exceptions.ConnectionError as e:
        print(f"❌ 连接错误: {e}")
        return False
    except requests.exceptions.Timeout as e:
        print(f"❌ 超时错误: {e}")
        return False
    except Exception as e:
        print(f"❌ 未知错误: {e}")
        return False

async def test_async_connection():
    """
    测试异步连接到Tavily API
    
    Returns:
        bool: 连接是否成功
    """
    api_key = os.getenv('TAVILY_API_KEY')
    if not api_key:
        print("❌ 错误: 未找到TAVILY_API_KEY环境变量")
        return False
    
    params = {
        "api_key": api_key,
        "query": "test query",
        "max_results": 1,
        "search_depth": "basic"
    }
    
    try:
        print("🔄 正在测试异步连接...")
        
        # 设置连接器和超时
        connector = aiohttp.TCPConnector(
            limit=10,
            limit_per_host=5,
            ttl_dns_cache=300,
            use_dns_cache=True,
            ssl=False  # 临时禁用SSL验证来测试连接
        )
        
        timeout = aiohttp.ClientTimeout(total=30, connect=10)
        
        async with aiohttp.ClientSession(
            connector=connector,
            timeout=timeout
        ) as session:
            async with session.post(
                "https://api.tavily.com/search",
                json=params
            ) as response:
                print(f"📊 响应状态码: {response.status}")
                print(f"📋 响应头: {dict(response.headers)}")
                
                if response.status == 200:
                    try:
                        text_data = await response.text()
                        result = json.loads(text_data)
                        print("✅ 异步连接成功!")
                        print(f"📄 响应数据: {json.dumps(result, indent=2, ensure_ascii=False)[:500]}...")
                        return True
                    except json.JSONDecodeError as e:
                        print(f"❌ JSON解析错误: {e}")
                        raw_text = await response.text()
                        print(f"📝 原始响应: {raw_text[:500]}...")
                        return False
                else:
                    error_text = await response.text()
                    print(f"❌ API请求失败: {response.status} - {error_text}")
                    return False
                    
    except aiohttp.ClientConnectorError as e:
        print(f"❌ 客户端连接错误: {e}")
        return False
    except aiohttp.ServerTimeoutError as e:
        print(f"❌ 服务器超时错误: {e}")
        return False
    except asyncio.TimeoutError as e:
        print(f"❌ 异步超时错误: {e}")
        return False
    except Exception as e:
        print(f"❌ 未知错误: {e}")
        return False

def main():
    """
    主函数：运行所有测试
    """
    print("🚀 开始Tavily API连接测试...")
    print("=" * 50)
    
    # 测试同步连接
    sync_success = test_sync_connection()
    print("\n" + "=" * 50)
    
    # 测试异步连接
    async_success = asyncio.run(test_async_connection())
    print("\n" + "=" * 50)
    
    # 总结结果
    print("📊 测试结果总结:")
    print(f"   同步连接: {'✅ 成功' if sync_success else '❌ 失败'}")
    print(f"   异步连接: {'✅ 成功' if async_success else '❌ 失败'}")
    
    if not sync_success and not async_success:
        print("\n🔧 建议的解决方案:")
        print("1. 检查网络连接")
        print("2. 验证TAVILY_API_KEY是否正确")
        print("3. 检查防火墙设置")
        print("4. 尝试使用代理")
        print("5. 联系Tavily支持")

if __name__ == "__main__":
    main()
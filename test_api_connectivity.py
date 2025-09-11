#!/usr/bin/env python3
"""
验证DeerFlow后端服务连通性的测试脚本
"""

import requests
import json
import time
from typing import Dict, Any

def test_basic_endpoints() -> Dict[str, Any]:
    """
    测试基础API端点的连通性
    
    Returns:
        Dict[str, Any]: 测试结果字典
    """
    base_url = "http://localhost:8000"
    results = {}
    
    # 测试端点列表
    endpoints = [
        {
            "name": "API文档",
            "url": f"{base_url}/docs",
            "method": "GET",
            "expected_status": 200
        },
        {
            "name": "服务配置",
            "url": f"{base_url}/api/config",
            "method": "GET",
            "expected_status": 200
        },
        {
            "name": "RAG配置",  
            "url": f"{base_url}/api/rag/config",
            "method": "GET",
            "expected_status": 200
        },
        {
            "name": "RAG资源",
            "url": f"{base_url}/api/rag/resources",
            "method": "GET",
            "expected_status": 200
        }
    ]
    
    print("=" * 60)
    print("DeerFlow 后端服务连通性测试")
    print("=" * 60)
    
    for endpoint in endpoints:
        try:
            print(f"\n测试 {endpoint['name']}...")
            
            if endpoint['method'] == 'GET':
                response = requests.get(endpoint['url'], timeout=10)
            
            status_ok = response.status_code == endpoint['expected_status']
            
            results[endpoint['name']] = {
                "status_code": response.status_code,
                "success": status_ok,
                "response_time": response.elapsed.total_seconds(),
                "content_type": response.headers.get('content-type', 'N/A')
            }
            
            if status_ok:
                print(f"✅ 成功 - 状态码: {response.status_code}")
                print(f"   响应时间: {response.elapsed.total_seconds():.3f}秒")
                
                # 显示部分响应内容
                if 'application/json' in response.headers.get('content-type', ''):
                    try:
                        json_data = response.json()
                        print(f"   响应数据: {json.dumps(json_data, ensure_ascii=False, indent=2)[:200]}...")
                    except:
                        print(f"   响应长度: {len(response.text)} 字符")
                else:
                    print(f"   响应长度: {len(response.text)} 字符")
            else:
                print(f"❌ 失败 - 期望状态码: {endpoint['expected_status']}, 实际: {response.status_code}")
                
        except requests.exceptions.ConnectionError:
            print(f"❌ 连接失败 - 无法连接到 {endpoint['url']}")
            results[endpoint['name']] = {
                "status_code": None,
                "success": False,
                "error": "连接失败"
            }
        except requests.exceptions.Timeout:
            print(f"❌ 超时 - 请求 {endpoint['url']} 超时")
            results[endpoint['name']] = {
                "status_code": None,
                "success": False,
                "error": "请求超时"
            }
        except Exception as e:
            print(f"❌ 错误 - {str(e)}")
            results[endpoint['name']] = {
                "status_code": None,
                "success": False,
                "error": str(e)
            }
    
    return results

def test_chat_stream_endpoint() -> Dict[str, Any]:
    """
    测试流式聊天API端点
    
    Returns:
        Dict[str, Any]: 测试结果
    """
    print("\n" + "=" * 60)
    print("测试流式聊天API")
    print("=" * 60)
    
    url = "http://localhost:8000/api/chat/stream"
    
    # 简单的测试负载
    payload = {
        "messages": [{"role": "user", "content": "Hello, this is a connectivity test"}],
        "thread_id": "test-connectivity",
        "auto_accepted_plan": True,
        "max_plan_iterations": 1,
        "max_step_num": 1,
        "enable_background_investigation": False,
        "report_style": "popular_science"
    }
    
    headers = {
        "Content-Type": "application/json",
        "Origin": "http://localhost:3000"
    }
    
    try:
        print("发送流式聊天请求...")
        response = requests.post(url, json=payload, headers=headers, timeout=30, stream=True)
        
        if response.status_code == 200:
            print("✅ 流式API连接成功")
            print(f"   状态码: {response.status_code}")
            print(f"   内容类型: {response.headers.get('content-type', 'N/A')}")
            
            # 读取前几行流式响应
            print("   流式响应示例:")
            line_count = 0
            for line in response.iter_lines(decode_unicode=True):
                if line and line_count < 3:
                    print(f"     {line[:100]}...")
                    line_count += 1
                elif line_count >= 3:
                    break
            
            return {
                "success": True,
                "status_code": response.status_code,
                "content_type": response.headers.get('content-type', 'N/A')
            }
        else:
            print(f"❌ 流式API失败 - 状态码: {response.status_code}")
            print(f"   错误响应: {response.text[:200]}...")
            return {
                "success": False,
                "status_code": response.status_code,
                "error": response.text[:200]
            }
            
    except requests.exceptions.ConnectionError:
        print("❌ 流式API连接失败")
        return {"success": False, "error": "连接失败"}
    except requests.exceptions.Timeout:
        print("❌ 流式API请求超时")
        return {"success": False, "error": "请求超时"}
    except Exception as e:
        print(f"❌ 流式API错误: {str(e)}")
        return {"success": False, "error": str(e)}

def print_summary(basic_results: Dict[str, Any], stream_result: Dict[str, Any]):
    """
    打印测试结果摘要
    
    Args:
        basic_results: 基础端点测试结果
        stream_result: 流式API测试结果
    """
    print("\n" + "=" * 60)
    print("测试结果摘要")
    print("=" * 60)
    
    # 统计基础端点结果
    total_basic = len(basic_results)
    success_basic = sum(1 for result in basic_results.values() if result.get('success', False))
    
    print(f"\n基础API端点: {success_basic}/{total_basic} 成功")
    for name, result in basic_results.items():
        status = "✅" if result.get('success', False) else "❌"
        print(f"  {status} {name}")
    
    # 流式API结果
    stream_status = "✅" if stream_result.get('success', False) else "❌"
    print(f"\n流式聊天API: {stream_status} {'成功' if stream_result.get('success', False) else '失败'}")
    
    # 总体状态
    all_success = success_basic == total_basic and stream_result.get('success', False)
    print(f"\n总体状态: {'✅ 所有测试通过，服务运行正常' if all_success else '❌ 部分测试失败，请检查服务配置'}")
    
    if all_success:
        print("\n🎉 DeerFlow后端服务连通性验证成功！")
        print("   - API文档地址: http://localhost:8000/docs")
        print("   - 服务配置正常")
        print("   - 流式聊天功能可用")
    else:
        print("\n⚠️  请检查以下问题:")
        print("   - 确认后端服务已启动")
        print("   - 检查端口8000是否被占用")
        print("   - 验证配置文件设置")

if __name__ == "__main__":
    # 执行测试
    basic_results = test_basic_endpoints()
    stream_result = test_chat_stream_endpoint()
    
    # 打印摘要
    print_summary(basic_results, stream_result)
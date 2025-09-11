#!/usr/bin/env python3
"""
测试流式API的连接和响应
"""

import asyncio
import aiohttp
import json

async def test_stream_api():
    """测试流式API"""
    url = "http://localhost:8000/api/chat/stream"
    
    payload = {
        "messages": [{"role": "user", "content": "Hello, this is a test message"}],
        "thread_id": "test-123",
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
        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            print(f"Sending request to {url}...")
            
            async with session.post(url, json=payload, headers=headers) as response:
                print(f"Response status: {response.status}")
                print(f"Response headers: {dict(response.headers)}")
                
                if response.status != 200:
                    error_text = await response.text()
                    print(f"Error response: {error_text}")
                    return
                
                print("\nStreaming response:")
                print("-" * 50)
                
                event_count = 0
                async for line in response.content:
                    line_str = line.decode('utf-8')
                    if line_str.strip():
                        print(f"Raw line: {repr(line_str)}")
                        
                        # 尝试解析事件
                        if line_str.startswith('event:') or line_str.startswith('data:'):
                            print(f"Event data: {line_str.strip()}")
                            event_count += 1
                            
                            if event_count > 10:  # 限制输出数量
                                print("... (truncated after 10 events)")
                                break
                
                print("-" * 50)
                print(f"Total events received: {event_count}")
                print("Stream test completed successfully!")
                
    except asyncio.TimeoutError:
        print("Request timed out")
    except aiohttp.ClientError as e:
        print(f"Client error: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("Testing stream API...")
    asyncio.run(test_stream_api())
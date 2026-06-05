import asyncio
import json
import sys
import os

sys.path.insert(0, '/Users/rakeshjiyani/Downloads/workspace-2215a5a2-edd6-4228-8dee-99b7414ba237 2/mini-services/ai-engine')

from app.agents.deployment_agent import LocalDeploymentAgent

async def main():
    p = '/Users/rakeshjiyani/Downloads/workspace-2215a5a2-edd6-4228-8dee-99b7414ba237 2/mini-services/ai-engine/checkpoints/code-89b6fafe.json'
    with open(p, 'r') as f:
        data = json.load(f)
    
    workspace = '/Users/rakeshjiyani/Downloads/workspace-2215a5a2-edd6-4228-8dee-99b7414ba237 2/mini-services/ai-engine/storage/generated/code-89b6fafe'
    
    async def log_cb(agent, message, color, kind):
        print(f"[{agent}] [{kind}] {message}")
        
    agent = LocalDeploymentAgent(workspace, data, log_cb)
    print("Detecting stack...")
    stack = agent._detect_stack()
    print("Stack detected:", stack)
    print()
    print("Generating deployment script...")
    script_path = await agent.generate_deployment_script()
    print("Script generated at:", script_path)

if __name__ == '__main__':
    asyncio.run(main())

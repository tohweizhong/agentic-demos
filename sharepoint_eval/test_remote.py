import os
import sys
from vertexai.preview import reasoning_engines
import vertexai

def main():
    project = "weizhong-project03"
    location = "us-central1"
    engine_id = "2301685205993259008"
    resource_name = f"projects/{project}/locations/{location}/reasoningEngines/{engine_id}"
    
    print(f"Initializing Vertex AI with project={project}, location={location}...")
    vertexai.init(project=project, location=location)
    
    print(f"Loading Reasoning Engine: {resource_name}...")
    try:
        remote_app = reasoning_engines.ReasoningEngine(resource_name)
        print("Reasoning Engine loaded successfully!")
        
        print("Attributes of remote_app:")
        print(dir(remote_app))
        
        print("Attributes of execution_api_client:")
        print(dir(remote_app.execution_api_client))
        
        # Let's try calling stream_query_reasoning_engine through execution_api_client
        try:
            print("Attempting execution_api_client.stream_query_reasoning_engine(...) directly...")
            stream = remote_app.execution_api_client.stream_query_reasoning_engine(
                request={
                    "name": resource_name,
                    "input": {
                        "message": "locate the file named corporate transactions and summarize its file contents. if you find multiple relevant files, summarize all of them.",
                        "user_id": "test_user"
                    },
                    "class_method": "stream_query"
                }
            )
            print("\n--- Streaming Response from Deployed Reasoning Engine ---")
            for chunk in stream:
                # The response chunk is google.api.HttpBody, let's decode its data as string/json
                if hasattr(chunk, "data"):
                    data_str = chunk.data.decode("utf-8", errors="replace")
                    print(data_str)
                else:
                    print(chunk)
            print("-----------------------------------------------")
        except Exception as e:
            print(f"execution_api_client.stream_query_reasoning_engine failed: {e}", file=sys.stderr)
            
    except Exception as e:
        print(f"General error occurred: {e}", file=sys.stderr)

if __name__ == "__main__":
    main()

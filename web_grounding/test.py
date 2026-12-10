import json
from google import genai
from google.genai import types
from google.genai.types import (
    EnterpriseWebSearch,
    GoogleSearch,
    GenerateContentConfig,
    HttpOptions,
    Tool
)
# from google.protobuf.json_format import MessageToDict

prompt = "What is the news about the person Ng Kheng Wah according to the given <grounding url> only.<grounding url>:https://www.todayonline.com/singapore/jail-director-spore-firm-shipped-more-s6-million-luxury-goods-north-korea<grounding url>"

prompt2 = "What is the news about the person Ng Kheng Wah?"

client = genai.Client(http_options=HttpOptions(api_version="v1"))

# response = client.models.generate_content(
#     model="gemini-2.5-flash",
#     contents=prompt,
#     config=GenerateContentConfig(
#         tools=[
#             # Use Enterprise Web Search Tool
#             Tool(enterprise_web_search=EnterpriseWebSearch())
#         ],
#     ),
# )

# gemini 2.5
response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=prompt,
    config=GenerateContentConfig(
        thinking_config=types.ThinkingConfig(thinking_budget=0),
        tools=[
            # Use Enterprise Web Search Tool
            Tool(enterprise_web_search=EnterpriseWebSearch())
        ],
    ),
)

# gemini 3.0
response = client.models.generate_content(
    model="gemini-3-flash-preview",
    contents=prompt,
    config=GenerateContentConfig(
        thinking_config=types.ThinkingConfig(thinking_level="minimal"),
        tools=[
            # Use Enterprise Web Search Tool
            Tool(enterprise_web_search=EnterpriseWebSearch())
        ],
    ),
)


# print(response.text)
# print("DIR")
# print(dir(response))
# print(response.to_json_dict)
# print(type(response.to_json_dict()))

response_dict = response.to_json_dict()
with open('response.json', 'w') as f:
    json.dump(response_dict, f)

# this show confidence scores
print(response.candidates[0].grounding_metadata.grounding_supports[0])
# why confidence_scores is None

# confidence_scores=None grounding_chunk_indices=[0, 1] segment=Segment(
#   end_index=174,
#   text='In late 2019, Singaporean businessman Ng Kheng Wah was sentenced to 34 months in jail for supplying luxury goods to North Korea, a violation of United Nations (UN) sanctions.'
# )
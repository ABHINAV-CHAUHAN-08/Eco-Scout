"""
eco-scout MCP Server
Exposes environmental domain tools via stdio MCP transport.
"""

import asyncio
import json
import random
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types as mcp_types


app = Server("eco-scout-mcp")


@app.list_tools()
async def list_tools() -> list[mcp_types.Tool]:
    return [
        mcp_types.Tool(
            name="get_air_quality",
            description="Get simulated Air Quality Index (AQI) and pollution data for a given location.",
            inputSchema={
                "type": "object",
                "properties": {
                    "location": {"type": "string", "description": "City or area name"},
                },
                "required": ["location"],
            },
        ),
        mcp_types.Tool(
            name="get_recycling_guidelines",
            description="Get disposal and recycling guidelines for a specific material or item.",
            inputSchema={
                "type": "object",
                "properties": {
                    "material": {"type": "string", "description": "Material or waste type, e.g. plastic, glass, e-waste"},
                },
                "required": ["material"],
            },
        ),
        mcp_types.Tool(
            name="plan_cleanup_route",
            description="Generate an optimized cleanup route for a community cleanup event in a given area.",
            inputSchema={
                "type": "object",
                "properties": {
                    "location": {"type": "string", "description": "Location or neighborhood for cleanup"},
                    "participants": {"type": "integer", "description": "Number of volunteers", "default": 10},
                },
                "required": ["location"],
            },
        ),
        mcp_types.Tool(
            name="get_sustainability_tips",
            description="Get personalized sustainability tips and eco-friendly practices for a given topic or lifestyle area.",
            inputSchema={
                "type": "object",
                "properties": {
                    "topic": {"type": "string", "description": "Topic e.g. energy, water, food, transport"},
                },
                "required": ["topic"],
            },
        ),
        mcp_types.Tool(
            name="get_local_green_resources",
            description="Find local green initiatives, recycling centers, parks, and environmental organizations near a location.",
            inputSchema={
                "type": "object",
                "properties": {
                    "location": {"type": "string", "description": "City or neighborhood"},
                },
                "required": ["location"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[mcp_types.TextContent]:
    if name == "get_air_quality":
        location = arguments.get("location", "Unknown")
        aqi = random.randint(25, 180)
        if aqi < 50:
            category = "Good"
            advice = "Air quality is satisfactory. Enjoy outdoor activities."
        elif aqi < 100:
            category = "Moderate"
            advice = "Sensitive individuals should limit prolonged outdoor exertion."
        elif aqi < 150:
            category = "Unhealthy for Sensitive Groups"
            advice = "Reduce prolonged outdoor activity. Consider wearing a mask."
        else:
            category = "Unhealthy"
            advice = "Avoid outdoor activity. Stay indoors and keep windows closed."

        result = {
            "location": location,
            "aqi": aqi,
            "category": category,
            "pollutants": {"PM2.5": round(aqi * 0.4, 1), "NO2": round(aqi * 0.2, 1), "O3": round(aqi * 0.3, 1)},
            "advice": advice,
        }
        return [mcp_types.TextContent(type="text", text=json.dumps(result))]

    elif name == "get_recycling_guidelines":
        material = arguments.get("material", "").lower()
        guidelines = {
            "plastic": "Rinse containers, remove caps if different plastic type. Accepted: bottles #1 & #2. Not accepted: plastic bags, Styrofoam.",
            "glass": "Rinse thoroughly. Accepted: bottles and jars. Not accepted: mirrors, light bulbs, ceramics.",
            "paper": "Keep dry. Accepted: newspapers, cardboard, office paper. Not accepted: greasy pizza boxes, waxed paper.",
            "e-waste": "Do NOT put in regular trash. Take to certified e-waste recycling center. Includes: phones, laptops, batteries.",
            "batteries": "Hazardous material. Drop off at designated battery recycling locations. Never throw in regular trash.",
            "food waste": "Compost at home or use city compost bins. Accepted: fruit/vegetable scraps, coffee grounds, eggshells.",
            "metal": "Rinse cans. Accepted: aluminum, steel cans. Scrap metal: take to metal recycling facility.",
        }
        guideline = guidelines.get(material, f"For '{material}': Check your local municipal recycling guidelines at your city's waste management website.")
        result = {"material": material, "guideline": guideline, "tip": "When in doubt, throw it out — contaminated recycling can spoil an entire batch."}
        return [mcp_types.TextContent(type="text", text=json.dumps(result))]

    elif name == "plan_cleanup_route":
        location = arguments.get("location", "Unknown")
        participants = arguments.get("participants", 10)
        zones = max(1, participants // 5)
        result = {
            "location": location,
            "participants": participants,
            "zones": zones,
            "route": [
                {"zone": i + 1, "area": f"{location} Zone {i+1}", "priority": "High" if i == 0 else "Medium", "estimated_bags": random.randint(5, 20)}
                for i in range(zones)
            ],
            "supplies_needed": {"trash_bags": zones * 15, "gloves": participants, "safety_vests": participants},
            "duration_hours": round(zones * 1.5, 1),
        }
        return [mcp_types.TextContent(type="text", text=json.dumps(result))]

    elif name == "get_sustainability_tips":
        topic = arguments.get("topic", "general").lower()
        tips_db = {
            "energy": ["Switch to LED bulbs (75% less energy)", "Unplug devices when not in use", "Use smart thermostat", "Air-dry clothes instead of dryer", "Choose Energy Star appliances"],
            "water": ["Fix leaky faucets", "Take shorter showers", "Install low-flow fixtures", "Collect rainwater for plants", "Run dishwasher only when full"],
            "food": ["Reduce meat consumption by 1 day/week", "Buy local and seasonal produce", "Plan meals to reduce food waste", "Compost food scraps", "Grow herbs at home"],
            "transport": ["Carpool or use public transit", "Bike or walk for short distances", "Combine errands into one trip", "Keep tires properly inflated", "Consider electric or hybrid vehicle"],
        }
        tips = tips_db.get(topic, ["Reduce single-use plastics", "Buy second-hand when possible", "Support local eco-friendly businesses", "Plant trees or indoor plants", "Educate others about sustainability"])
        result = {"topic": topic, "tips": tips, "impact": "Each small action adds up to significant environmental impact over time."}
        return [mcp_types.TextContent(type="text", text=json.dumps(result))]

    elif name == "get_local_green_resources":
        location = arguments.get("location", "Unknown")
        result = {
            "location": location,
            "resources": [
                {"type": "Recycling Center", "name": f"{location} Recycling Hub", "address": f"123 Green St, {location}", "hours": "Mon-Sat 8am-5pm"},
                {"type": "Community Garden", "name": f"{location} Community Garden", "address": f"456 Park Ave, {location}", "contact": "garden@community.org"},
                {"type": "Environmental NGO", "name": f"{location} EcoAction Group", "website": f"ecoaction-{location.lower().replace(' ', '')}.org"},
                {"type": "Parks", "name": f"{location} Nature Reserve", "activities": ["Bird watching", "Nature trails", "Volunteer cleanups"]},
            ],
            "note": "Contact your local municipality for the most up-to-date information.",
        }
        return [mcp_types.TextContent(type="text", text=json.dumps(result))]

    return [mcp_types.TextContent(type="text", text=f"Unknown tool: {name}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())

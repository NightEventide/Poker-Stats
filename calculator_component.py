from pathlib import Path

import streamlit.components.v1 as components


calculator_component = components.declare_component(
    "poker_calculator",
    path=str(Path(__file__).resolve().with_name("calculator_bridge")),
)

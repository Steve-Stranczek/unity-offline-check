"""The URP SurfaceInput.hlsl stand-in resolves from a shader and declares what Lit-style shaders use."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import offline_shader_compile as shader

SURFACE_INPUT = "Packages/com.unity.render-pipelines.universal/ShaderLibrary/SurfaceInput.hlsl"

SHADER = f"""Shader "Tests/SurfaceInput"
{{
    SubShader
    {{
        Pass
        {{
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma shader_feature_local _NORMALMAP
            #pragma shader_feature_local _ALPHATEST_ON
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "{SURFACE_INPUT}"

            half4 _BaseColor;
            half _Cutoff;

            struct Attributes {{ float4 positionOS : POSITION; float2 uv : TEXCOORD0; }};
            struct Varyings {{ float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; }};

            Varyings vert(Attributes input)
            {{
                Varyings output;
                output.positionCS = TransformObjectToHClip(input.positionOS.xyz);
                output.uv = input.uv;
                return output;
            }}

            half4 frag(Varyings input) : SV_Target
            {{
                half4 albedoAlpha = SampleAlbedoAlpha(input.uv, TEXTURE2D_ARGS(_BaseMap, sampler_BaseMap));
                SurfaceData surface = (SurfaceData)0;
                surface.alpha = Alpha(albedoAlpha.a, _BaseColor, _Cutoff);
                surface.albedo = albedoAlpha.rgb * _BaseColor.rgb;
                surface.normalTS = SampleNormal(input.uv, TEXTURE2D_ARGS(_BumpMap, sampler_BumpMap));
                surface.emission = SampleEmission(input.uv, half3(1, 1, 1), TEXTURE2D_ARGS(_EmissionMap, sampler_EmissionMap));
                return half4(surface.albedo + surface.emission + surface.normalTS * 0, surface.alpha);
            }}
            ENDHLSL
        }}
    }}
}}
"""


def write_project(root: Path) -> Path:
    path = root / "Assets" / "SurfaceInput.shader"
    path.parent.mkdir(parents=True)
    path.write_text(SHADER)
    return path


def test_surface_input_include_resolves(tmp_path):
    path = write_project(tmp_path)
    found = shader.resolve_include(SURFACE_INPUT, path, shader.include_roots(tmp_path))
    assert found == (shader.STUBS / SURFACE_INPUT).resolve()

    includes = shader.transitive_includes(path, [path.parent, *shader.include_roots(tmp_path)])
    assert found in includes

    jobs = shader.shader_jobs(path, shader.include_roots(tmp_path))
    assert jobs
    for name in ("struct SurfaceData", "SampleAlbedoAlpha", "SampleNormal", "SampleEmission",
                 "TEXTURE2D(_BaseMap)", "AlphaDiscard", "UnpackNormalScale"):
        assert name in jobs[0].unit_text


def test_surface_input_compiles(tmp_path):
    compiler, _ = shader.find_compiler()
    if compiler is None:
        pytest.skip("no dxc or fxc available")
    write_project(tmp_path)
    assert shader.main(["--project", str(tmp_path)]) == 0

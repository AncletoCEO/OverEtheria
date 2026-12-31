// Minimal Dear ImGui renderer backend for modern wgpu-native (v24+, WGPUStringView ABI).
// Replaces imgui_impl_wgpu.cpp from ImGui v1.91.8 which targets pre-WGPUStringView webgpu.h.

#include "imgui.h"
#include <webgpu/webgpu.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace ps2ui::wgpu24 {

namespace {

constexpr const char *kShaderWgsl = R"(
struct Uniforms {
    mvp: mat4x4<f32>,
};
@group(0) @binding(0) var<uniform> u: Uniforms;
@group(0) @binding(1) var s: sampler;
@group(0) @binding(2) var t: texture_2d<f32>;

struct VsIn {
    @location(0) pos: vec2<f32>,
    @location(1) uv: vec2<f32>,
    @location(2) col: vec4<f32>,
};

struct VsOut {
    @builtin(position) pos: vec4<f32>,
    @location(0) uv: vec2<f32>,
    @location(1) col: vec4<f32>,
};

@vertex
fn vs_main(in: VsIn) -> VsOut {
    var out: VsOut;
    out.pos = u.mvp * vec4<f32>(in.pos, 0.0, 1.0);
    out.uv = in.uv;
    out.col = in.col;
    return out;
}

@fragment
fn fs_main(in: VsOut) -> @location(0) vec4<f32> {
    let tex = textureSample(t, s, in.uv);
    return in.col * tex;
}
)";

WGPUStringView sv(const char *s) {
    WGPUStringView v = WGPU_STRING_VIEW_INIT;
    v.data = s;
    v.length = s ? std::strlen(s) : 0;
    return v;
}

struct State {
    WGPUDevice device = nullptr;
    WGPUQueue queue = nullptr;
    WGPUTextureFormat format = WGPUTextureFormat_BGRA8Unorm;

    WGPURenderPipeline pipeline = nullptr;
    WGPUBindGroupLayout bgl = nullptr;
    WGPUBindGroup bind_group = nullptr;
    WGPUBuffer uniform_buf = nullptr;
    WGPUSampler sampler = nullptr;
    WGPUTexture font_tex = nullptr;
    WGPUTextureView font_view = nullptr;

    WGPUBuffer vb = nullptr;
    WGPUBuffer ib = nullptr;
    std::size_t vb_cap = 0;
    std::size_t ib_cap = 0;
    std::vector<ImDrawVert> vb_cpu;
    std::vector<ImDrawIdx> ib_cpu;
};

State g;

void release_buffers() {
    if (g.vb) { wgpuBufferRelease(g.vb); g.vb = nullptr; }
    if (g.ib) { wgpuBufferRelease(g.ib); g.ib = nullptr; }
    g.vb_cap = g.ib_cap = 0;
}

void ensure_buffers(std::size_t vtx_count, std::size_t idx_count) {
    if (vtx_count > g.vb_cap) {
        if (g.vb) wgpuBufferRelease(g.vb);
        g.vb_cap = std::max<std::size_t>(vtx_count + 2048, 8192);
        WGPUBufferDescriptor bd = WGPU_BUFFER_DESCRIPTOR_INIT;
        bd.label = sv("imgui_vb");
        bd.usage = WGPUBufferUsage_Vertex | WGPUBufferUsage_CopyDst;
        bd.size = ((g.vb_cap * sizeof(ImDrawVert)) + 3u) & ~std::size_t{3};
        g.vb = wgpuDeviceCreateBuffer(g.device, &bd);
    }
    if (idx_count > g.ib_cap) {
        if (g.ib) wgpuBufferRelease(g.ib);
        g.ib_cap = std::max<std::size_t>(idx_count + 4096, 16384);
        WGPUBufferDescriptor bd = WGPU_BUFFER_DESCRIPTOR_INIT;
        bd.label = sv("imgui_ib");
        bd.usage = WGPUBufferUsage_Index | WGPUBufferUsage_CopyDst;
        bd.size = ((g.ib_cap * sizeof(ImDrawIdx)) + 3u) & ~std::size_t{3};
        g.ib = wgpuDeviceCreateBuffer(g.device, &bd);
    }
}

void create_font_texture() {
    ImGuiIO &io = ImGui::GetIO();
    unsigned char *pixels = nullptr;
    int width = 0, height = 0;
    io.Fonts->GetTexDataAsRGBA32(&pixels, &width, &height);

    WGPUTextureDescriptor td = WGPU_TEXTURE_DESCRIPTOR_INIT;
    td.label = sv("imgui_font");
    td.dimension = WGPUTextureDimension_2D;
    td.size = {static_cast<std::uint32_t>(width), static_cast<std::uint32_t>(height), 1};
    td.sampleCount = 1;
    td.format = WGPUTextureFormat_RGBA8Unorm;
    td.mipLevelCount = 1;
    td.usage = WGPUTextureUsage_CopyDst | WGPUTextureUsage_TextureBinding;
    g.font_tex = wgpuDeviceCreateTexture(g.device, &td);

    WGPUTexelCopyTextureInfo dst = WGPU_TEXEL_COPY_TEXTURE_INFO_INIT;
    dst.texture = g.font_tex;
    dst.mipLevel = 0;
    dst.aspect = WGPUTextureAspect_All;

    WGPUTexelCopyBufferLayout layout = WGPU_TEXEL_COPY_BUFFER_LAYOUT_INIT;
    layout.offset = 0;
    layout.bytesPerRow = static_cast<std::uint32_t>(width * 4);
    layout.rowsPerImage = static_cast<std::uint32_t>(height);

    WGPUExtent3D extent = WGPU_EXTENT_3D_INIT;
    extent.width = static_cast<std::uint32_t>(width);
    extent.height = static_cast<std::uint32_t>(height);
    extent.depthOrArrayLayers = 1;

    wgpuQueueWriteTexture(g.queue, &dst, pixels, static_cast<std::size_t>(width) * height * 4, &layout, &extent);
    g.font_view = wgpuTextureCreateView(g.font_tex, nullptr);
    io.Fonts->SetTexID(reinterpret_cast<ImTextureID>(g.font_view));
}

}  // namespace

bool init(void *device_ptr, void *queue_ptr, std::uint32_t surface_format) {
    g = State{};
    g.device = static_cast<WGPUDevice>(device_ptr);
    g.queue = static_cast<WGPUQueue>(queue_ptr);
    g.format = static_cast<WGPUTextureFormat>(surface_format);
    if (!g.device || !g.queue) return false;

    create_font_texture();

    WGPUSamplerDescriptor sd = WGPU_SAMPLER_DESCRIPTOR_INIT;
    sd.minFilter = WGPUFilterMode_Linear;
    sd.magFilter = WGPUFilterMode_Linear;
    sd.mipmapFilter = WGPUMipmapFilterMode_Linear;
    sd.addressModeU = WGPUAddressMode_ClampToEdge;
    sd.addressModeV = WGPUAddressMode_ClampToEdge;
    sd.addressModeW = WGPUAddressMode_ClampToEdge;
    sd.maxAnisotropy = 1;
    g.sampler = wgpuDeviceCreateSampler(g.device, &sd);

    WGPUBufferDescriptor ubd = WGPU_BUFFER_DESCRIPTOR_INIT;
    ubd.label = sv("imgui_uniforms");
    ubd.usage = WGPUBufferUsage_Uniform | WGPUBufferUsage_CopyDst;
    ubd.size = 64;
    g.uniform_buf = wgpuDeviceCreateBuffer(g.device, &ubd);

    WGPUBindGroupLayoutEntry bgl_entries[3] = {};
    bgl_entries[0] = WGPU_BIND_GROUP_LAYOUT_ENTRY_INIT;
    bgl_entries[0].binding = 0;
    bgl_entries[0].visibility = WGPUShaderStage_Vertex;
    bgl_entries[0].buffer.type = WGPUBufferBindingType_Uniform;
    bgl_entries[0].buffer.minBindingSize = 64;

    bgl_entries[1] = WGPU_BIND_GROUP_LAYOUT_ENTRY_INIT;
    bgl_entries[1].binding = 1;
    bgl_entries[1].visibility = WGPUShaderStage_Fragment;
    bgl_entries[1].sampler.type = WGPUSamplerBindingType_Filtering;

    bgl_entries[2] = WGPU_BIND_GROUP_LAYOUT_ENTRY_INIT;
    bgl_entries[2].binding = 2;
    bgl_entries[2].visibility = WGPUShaderStage_Fragment;
    bgl_entries[2].texture.sampleType = WGPUTextureSampleType_Float;
    bgl_entries[2].texture.viewDimension = WGPUTextureViewDimension_2D;

    WGPUBindGroupLayoutDescriptor bgld = WGPU_BIND_GROUP_LAYOUT_DESCRIPTOR_INIT;
    bgld.entryCount = 3;
    bgld.entries = bgl_entries;
    g.bgl = wgpuDeviceCreateBindGroupLayout(g.device, &bgld);

    WGPUBindGroupEntry bg_entries[3] = {};
    bg_entries[0] = WGPU_BIND_GROUP_ENTRY_INIT;
    bg_entries[0].binding = 0;
    bg_entries[0].buffer = g.uniform_buf;
    bg_entries[0].size = 64;

    bg_entries[1] = WGPU_BIND_GROUP_ENTRY_INIT;
    bg_entries[1].binding = 1;
    bg_entries[1].sampler = g.sampler;

    bg_entries[2] = WGPU_BIND_GROUP_ENTRY_INIT;
    bg_entries[2].binding = 2;
    bg_entries[2].textureView = g.font_view;

    WGPUBindGroupDescriptor bgd = WGPU_BIND_GROUP_DESCRIPTOR_INIT;
    bgd.layout = g.bgl;
    bgd.entryCount = 3;
    bgd.entries = bg_entries;
    g.bind_group = wgpuDeviceCreateBindGroup(g.device, &bgd);

    WGPUShaderSourceWGSL wgsl = WGPU_SHADER_SOURCE_WGSL_INIT;
    wgsl.chain.sType = WGPUSType_ShaderSourceWGSL;
    wgsl.code = sv(kShaderWgsl);
    WGPUShaderModuleDescriptor smd = WGPU_SHADER_MODULE_DESCRIPTOR_INIT;
    smd.nextInChain = &wgsl.chain;
    WGPUShaderModule mod = wgpuDeviceCreateShaderModule(g.device, &smd);

    WGPUPipelineLayoutDescriptor pld = WGPU_PIPELINE_LAYOUT_DESCRIPTOR_INIT;
    pld.bindGroupLayoutCount = 1;
    pld.bindGroupLayouts = &g.bgl;
    WGPUPipelineLayout pl = wgpuDeviceCreatePipelineLayout(g.device, &pld);

    WGPUVertexAttribute attrs[3] = {};
    attrs[0] = WGPU_VERTEX_ATTRIBUTE_INIT;
    attrs[0].format = WGPUVertexFormat_Float32x2;
    attrs[0].offset = offsetof(ImDrawVert, pos);
    attrs[0].shaderLocation = 0;

    attrs[1] = WGPU_VERTEX_ATTRIBUTE_INIT;
    attrs[1].format = WGPUVertexFormat_Float32x2;
    attrs[1].offset = offsetof(ImDrawVert, uv);
    attrs[1].shaderLocation = 1;

    attrs[2] = WGPU_VERTEX_ATTRIBUTE_INIT;
    attrs[2].format = WGPUVertexFormat_Unorm8x4;
    attrs[2].offset = offsetof(ImDrawVert, col);
    attrs[2].shaderLocation = 2;

    WGPUVertexBufferLayout vbl = WGPU_VERTEX_BUFFER_LAYOUT_INIT;
    vbl.stepMode = WGPUVertexStepMode_Vertex;
    vbl.arrayStride = sizeof(ImDrawVert);
    vbl.attributeCount = 3;
    vbl.attributes = attrs;

    WGPUBlendState blend = WGPU_BLEND_STATE_INIT;
    blend.color.operation = WGPUBlendOperation_Add;
    blend.color.srcFactor = WGPUBlendFactor_SrcAlpha;
    blend.color.dstFactor = WGPUBlendFactor_OneMinusSrcAlpha;
    blend.alpha.operation = WGPUBlendOperation_Add;
    blend.alpha.srcFactor = WGPUBlendFactor_One;
    blend.alpha.dstFactor = WGPUBlendFactor_OneMinusSrcAlpha;

    WGPUColorTargetState color_target = WGPU_COLOR_TARGET_STATE_INIT;
    color_target.format = g.format;
    color_target.blend = &blend;
    color_target.writeMask = WGPUColorWriteMask_All;

    WGPUFragmentState frag = WGPU_FRAGMENT_STATE_INIT;
    frag.module = mod;
    frag.entryPoint = sv("fs_main");
    frag.targetCount = 1;
    frag.targets = &color_target;

    WGPURenderPipelineDescriptor rpd = WGPU_RENDER_PIPELINE_DESCRIPTOR_INIT;
    rpd.label = sv("imgui_pipeline");
    rpd.layout = pl;
    rpd.vertex.module = mod;
    rpd.vertex.entryPoint = sv("vs_main");
    rpd.vertex.bufferCount = 1;
    rpd.vertex.buffers = &vbl;
    rpd.primitive.topology = WGPUPrimitiveTopology_TriangleList;
    rpd.primitive.cullMode = WGPUCullMode_None;
    rpd.multisample.count = 1;
    rpd.multisample.mask = 0xFFFFFFFFu;
    rpd.fragment = &frag;

    g.pipeline = wgpuDeviceCreateRenderPipeline(g.device, &rpd);
    wgpuPipelineLayoutRelease(pl);
    wgpuShaderModuleRelease(mod);

    ImGuiIO &io = ImGui::GetIO();
    io.BackendRendererName = "imgui_wgpu_v24";
    io.BackendFlags |= ImGuiBackendFlags_RendererHasVtxOffset;
    return g.pipeline != nullptr;
}

void shutdown() {
    release_buffers();
    if (g.pipeline) { wgpuRenderPipelineRelease(g.pipeline); g.pipeline = nullptr; }
    if (g.bind_group) { wgpuBindGroupRelease(g.bind_group); g.bind_group = nullptr; }
    if (g.bgl) { wgpuBindGroupLayoutRelease(g.bgl); g.bgl = nullptr; }
    if (g.uniform_buf) { wgpuBufferRelease(g.uniform_buf); g.uniform_buf = nullptr; }
    if (g.sampler) { wgpuSamplerRelease(g.sampler); g.sampler = nullptr; }
    if (g.font_view) { wgpuTextureViewRelease(g.font_view); g.font_view = nullptr; }
    if (g.font_tex) { wgpuTextureRelease(g.font_tex); g.font_tex = nullptr; }
}

void render_draw_data(ImDrawData *dd, void *render_pass_ptr, std::uint32_t fb_w, std::uint32_t fb_h) {
    if (!dd || !g.pipeline || dd->TotalVtxCount == 0 || dd->TotalIdxCount == 0 || fb_w == 0 || fb_h == 0) return;

    const float L = dd->DisplayPos.x;
    const float R = dd->DisplayPos.x + dd->DisplaySize.x;
    const float T = dd->DisplayPos.y;
    const float B = dd->DisplayPos.y + dd->DisplaySize.y;
    if (R <= L || B <= T) return;

    const float mvp[16] = {
        2.0f / (R - L), 0.0f,           0.0f, 0.0f,
        0.0f,           2.0f / (T - B), 0.0f, 0.0f,
        0.0f,           0.0f,           0.5f, 0.0f,
        (R + L) / (L - R), (T + B) / (B - T), 0.5f, 1.0f,
    };
    wgpuQueueWriteBuffer(g.queue, g.uniform_buf, 0, mvp, sizeof mvp);

    ensure_buffers(static_cast<std::size_t>(dd->TotalVtxCount), static_cast<std::size_t>(dd->TotalIdxCount));
    g.vb_cpu.clear();
    g.ib_cpu.clear();
    g.vb_cpu.reserve(static_cast<std::size_t>(dd->TotalVtxCount));
    g.ib_cpu.reserve(static_cast<std::size_t>(dd->TotalIdxCount));
    for (int n = 0; n < dd->CmdListsCount; ++n) {
        const ImDrawList *cl = dd->CmdLists[n];
        g.vb_cpu.insert(g.vb_cpu.end(), cl->VtxBuffer.Data, cl->VtxBuffer.Data + cl->VtxBuffer.Size);
        g.ib_cpu.insert(g.ib_cpu.end(), cl->IdxBuffer.Data, cl->IdxBuffer.Data + cl->IdxBuffer.Size);
    }
    const std::size_t vb_bytes = ((g.vb_cpu.size() * sizeof(ImDrawVert)) + 3u) & ~std::size_t{3};
    const std::size_t ib_bytes = ((g.ib_cpu.size() * sizeof(ImDrawIdx)) + 3u) & ~std::size_t{3};
    if (vb_bytes) wgpuQueueWriteBuffer(g.queue, g.vb, 0, g.vb_cpu.data(), vb_bytes);
    if (ib_bytes) wgpuQueueWriteBuffer(g.queue, g.ib, 0, g.ib_cpu.data(), ib_bytes);

    auto rp = static_cast<WGPURenderPassEncoder>(render_pass_ptr);
    wgpuRenderPassEncoderSetPipeline(rp, g.pipeline);
    wgpuRenderPassEncoderSetBindGroup(rp, 0, g.bind_group, 0, nullptr);
    wgpuRenderPassEncoderSetVertexBuffer(rp, 0, g.vb, 0, vb_bytes);
    wgpuRenderPassEncoderSetIndexBuffer(rp, g.ib, sizeof(ImDrawIdx) == 2 ? WGPUIndexFormat_Uint16 : WGPUIndexFormat_Uint32, 0, ib_bytes);

    const ImVec2 clip_off = dd->DisplayPos;
    const ImVec2 clip_scale = dd->FramebufferScale;
    std::uint32_t global_vtx = 0, global_idx = 0;
    for (int n = 0; n < dd->CmdListsCount; ++n) {
        const ImDrawList *cl = dd->CmdLists[n];
        for (int ci = 0; ci < cl->CmdBuffer.Size; ++ci) {
            const ImDrawCmd &cmd = cl->CmdBuffer[ci];
            const float x0 = std::max(0.0f, (cmd.ClipRect.x - clip_off.x) * clip_scale.x);
            const float y0 = std::max(0.0f, (cmd.ClipRect.y - clip_off.y) * clip_scale.y);
            const float x1 = std::min(static_cast<float>(fb_w), (cmd.ClipRect.z - clip_off.x) * clip_scale.x);
            const float y1 = std::min(static_cast<float>(fb_h), (cmd.ClipRect.w - clip_off.y) * clip_scale.y);
            if (x1 <= x0 || y1 <= y0) continue;
            wgpuRenderPassEncoderSetScissorRect(rp, static_cast<std::uint32_t>(x0), static_cast<std::uint32_t>(y0),
                                                static_cast<std::uint32_t>(x1 - x0), static_cast<std::uint32_t>(y1 - y0));
            wgpuRenderPassEncoderDrawIndexed(rp, cmd.ElemCount, 1, cmd.IdxOffset + global_idx,
                                             static_cast<std::int32_t>(cmd.VtxOffset + global_vtx), 0);
        }
        global_vtx += static_cast<std::uint32_t>(cl->VtxBuffer.Size);
        global_idx += static_cast<std::uint32_t>(cl->IdxBuffer.Size);
    }
}

}  // namespace ps2ui::wgpu24

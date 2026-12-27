// bridge.metal (concatenated after bot.metal; compiled with Metal 2.2, min 10.15)
struct U {
    float4x4 vp, ivp, cv, pv, rv;
    float4 eye, res, out, ex;       // eye: xyz,t | res: w,h,1/w,1/h | out: W,H,shadeAmt,expo | ex: jx,jy,frame,wire
    float4 cap[8];                  // robot contact AO capsules
};

constexpr sampler LS(filter::linear, mip_filter::linear, address::clamp_to_edge);
constexpr sampler PS(filter::nearest, address::clamp_to_edge);
constexpr sampler SS(filter::linear, address::clamp_to_edge, compare_func::less_equal);
constexpr sampler WS(filter::linear, mip_filter::linear, s_address::repeat, t_address::clamp_to_edge);
constexpr sampler AS(filter::linear, mip_filter::linear, address::clamp_to_edge, max_anisotropy(8));
constant float3 LUM = float3(.25, .60, .15);

float ign(float2 p, float f) {
    p += 5.588238 * fract(f * .61803) * 64.0;
    return fract(52.9829189 * fract(dot(p, float2(.06711056, .00583715))));
}

float3 env_sample(texture2d<float> e, float3 d, float lod) {
    float2 q = float2(.5 + atan2(d.x, d.y) / 6.2831853, .5 - asin(clamp(d.z, -1., 1.)) / 3.1415927);
    return e.sample(WS, q, level(lod)).rgb;
}

// Parallax-corrected reflection inside the cylindrical bridge (radius ~6.8m, floor -0.12m, ceiling 4.2m)
float3 bridge_reflect(float3 w, float3 r) {
    float2 a = r.xy;
    float A = dot(a, a);
    float t_wall = 1e6;
    if (A > 1e-5) {
        float B = dot(w.xy, a);
        float C = dot(w.xy, w.xy) - 6.85 * 6.85;
        float disc = max(B * B - A * C, 0.0);
        t_wall = (-B + sqrt(disc)) / A;
    }
    float t_z = r.z > 1e-4 ? (4.15 - w.z) / r.z : (r.z < -1e-4 ? (-0.12 - w.z) / r.z : 1e6);
    float t = clamp(min(t_wall, t_z), 0.25, 16.0);
    float3 hit = w + r * t;
    return normalize(hit - float3(0.0, -0.45, 1.38));
}

float botsh(depth2d<float> sh, float3 w, float3 n, constant U& u, float2 px) {
    float4 s = u.rv * float4(w + n * .008, 1.0);
    if (any(abs(s.xy) > .98) || s.z > 1.0 || s.z < 0.0) return 1.0;
    float2 uv = s.xy * float2(.5, -.5) + .5;
    float a = ign(px, u.ex.z + 3.0) * 6.2832;
    float v = 0.0;
    for (int i = 0; i < 8; i++) {
        float l = sqrt((i + .5) / 8.0) * 2.8;
        float b = a + i * 2.39996;
        v += sh.sample_compare(SS, uv + float2(cos(b), sin(b)) * l / 1024.0, s.z - .0022);
    }
    return v / 8.0;
}

float caps(float3 w, float3 n, constant U& u) {
    float o = 1.0;
    for (int i = 0; i < 8; i++) {
        float3 d = u.cap[i].xyz - w;
        float l2 = dot(d, d), r = u.cap[i].w;
        if (r <= 0.0) continue;
        float nl = dot(n, d) / sqrt(l2 + 1e-5);
        o *= 1.0 - saturate(nl * .65 + .35) * saturate(r * r / max(l2, r * r)) * .78;
    }
    return o;
}

float2 vel(float3 c, float3 q) { return (c.xy / c.z - q.xy / q.z) * float2(.5, -.5); }
struct Fo { float4 c [[color(0)]]; float2 v [[color(1)]]; };

// ---- Bridge opaque, screen, and decal shaders -----------------------------------------------------
struct VBrg {
    packed_float3 p, n, irr;
    packed_float2 uv;
    float mid_edge;
};
struct BOut {
    float4 pos [[position]];
    float3 w, n, irr;
    float2 uv;
    float mid, edge;
    float3 c, q;
};

vertex BOut vbrg(uint i [[vertex_id]], const device VBrg* v [[buffer(0)]], constant U& u [[buffer(1)]]) {
    VBrg a = v[i];
    BOut o;
    o.w = float3(a.p);
    o.n = float3(a.n);
    o.irr = float3(a.irr);
    o.pos = u.vp * float4(o.w, 1.0);
    o.uv = float2(a.uv);
    int me = int(a.mid_edge + 0.5);
    o.mid = float(me & 63);
    o.edge = float((me >> 6) & 1);
    o.c = (u.cv * float4(o.w, 1.0)).xyw;
    o.q = (u.pv * float4(o.w, 1.0)).xyw;
    return o;
}

struct BrgMat { float3 al, em; float ro, me, cc; int pat; };
// pat: 0=paint, 1=leather, 2=brush, 3=blast, 4=tread, 5=fabric/rub/plast, 6=smooth/glass, 7=light, 8=screen, 9=decal
BrgMat get_brg_mat(int k) {
    BrgMat m; m.em = 0; m.cc = 0; m.me = 0; m.ro = .45; m.pat = 0; m.al = float3(.08);
    if      (k == 0)  { m.al = float3(.050,.060,.074); m.ro = .46; m.me = 0.0; m.pat = 0; }
    else if (k == 1)  { m.al = float3(.150,.165,.182); m.ro = .42; m.me = 0.0; m.pat = 0; }
    else if (k == 2)  { m.al = float3(.460,.455,.430); m.ro = .36; m.me = 0.0; m.pat = 0; }
    else if (k == 3)  { m.al = float3(.360,.030,.022); m.ro = .38; m.me = 0.0; m.cc = .35; m.pat = 0; }
    else if (k == 4)  { m.al = float3(.018,.018,.020); m.ro = .66; m.me = 0.0; m.pat = 5; }
    else if (k == 5)  { m.al = float3(.550,.560,.570); m.ro = .28; m.me = 1.0; m.pat = 2; }
    else if (k == 6)  { m.al = float3(.185,.195,.212); m.ro = .36; m.me = 1.0; m.pat = 3; }
    else if (k == 7)  { m.al = float3(.780,.790,.800); m.ro = .08; m.me = 1.0; m.pat = 6; }
    else if (k == 8)  { m.al = float3(.215,.024,.019); m.ro = .40; m.me = 0.0; m.cc = .22; m.pat = 1; }
    else if (k == 9)  { m.al = float3(.024,.024,.027); m.ro = .44; m.me = 0.0; m.cc = .18; m.pat = 1; }
    else if (k == 10) { m.al = float3(.065,.072,.082); m.ro = .52; m.me = 0.25; m.pat = 4; }
    else if (k == 11) { m.al = float3(.720,.500,.200); m.ro = .28; m.me = 1.0; m.pat = 2; }
    else if (k == 12) { m.al = float3(.004,.004,.006); m.ro = .05; m.me = 0.0; m.cc = 1.0; m.pat = 6; }
    else if (k == 13) { m.al = float3(.800,.440,.270); m.ro = .30; m.me = 1.0; m.pat = 2; }
    else if (k == 14) { m.al = float3(.580,.380,.030); m.ro = .44; m.me = 0.0; m.pat = 0; }
    else if (k == 15) { m.al = float3(.088,.096,.108); m.ro = .38; m.me = 0.55; m.pat = 3; }
    else if (k == 16) { m.al = float3(.028,.029,.032); m.ro = .46; m.me = 0.0; m.pat = 5; }
    else if (k == 17) { m.al = float3(.240,.245,.250); m.ro = .46; m.me = 0.0; m.pat = 5; }
    else if (k == 18) { m.al = float3(.420,.030,.022); m.ro = .38; m.me = 0.0; m.pat = 5; }
    else if (k == 19) { m.al = float3(.620,.400,.040); m.ro = .40; m.me = 0.0; m.pat = 5; }
    else if (k == 20) { m.al = float3(.050,.320,.400); m.ro = .40; m.me = 0.0; m.pat = 5; }
    else if (k == 21) { m.al = float3(.005,.005,.006); m.ro = .75; m.me = 0.0; m.pat = 6; }
    else if (k == 22) { m.al = float3(.030,.031,.035); m.ro = .82; m.me = 0.0; m.pat = 5; }
    else if (k == 32) { m.em = float3(.92,.96,1.0) * 3.2; m.pat = 7; }
    else if (k == 33) { m.em = float3(.16,.78,1.0) * 2.8; m.pat = 7; }
    else if (k == 34) { m.em = float3(1.0,.68,.38) * 1.4; m.pat = 7; } // dimmed warm lamp
    else if (k == 35) { m.em = float3(1.0,.08,.04) * 3.8; m.pat = 7; }
    else if (k == 36) { m.em = float3(1.0,.46,.05) * 3.6; m.pat = 7; }
    else if (k == 37) { m.em = float3(.12,1.0,.35) * 3.4; m.pat = 7; }
    else if (k == 38) { m.em = float3(.90,.95,1.0) * 5.2; m.pat = 7; }
    else if (k == 40) { m.al = float3(.003); m.ro = .05; m.cc = 1.0; m.pat = 8; }
    else if (k == 41) { m.al = float3(.8); m.ro = .45; m.pat = 9; }
    return m;
}

// Clean clay studio shading for Shaded mode (key 5)
float3 clay_shade(float3 w, float3 N, float3 V, float3 clay_col, float lm_lum, float sh) {
    float3 l1 = normalize(float3(-0.35, -0.55, 0.76));
    float3 l2 = normalize(float3( 0.65,  0.45, 0.45));
    float d1 = saturate(dot(N, l1)) * (.45 + .55 * sh);
    float d2 = saturate(dot(N, l2));
    float hemi = .5 + .5 * N.z;
    float ao = saturate(0.38 + 0.62 * smoothstep(0.02, 0.55, lm_lum));
    float rim = pow(1.0 - saturate(dot(N, V)), 3.0) * .16;
    return clay_col * ((.24 + .22 * hemi) * ao + d1 * .62 + d2 * .22) + rim * float3(.68, .76, .88);
}

fragment Fo fbrg(
    BOut i [[stage_in]],
    constant U& u [[buffer(1)]],
    texture2d<float> env  [[texture(1)]],
    texture2d<float> scr  [[texture(2)]],
    texture2d<float> dec  [[texture(3)]],
    depth2d<float>   bsh  [[texture(4)]],
    texture2d<float> we   [[texture(5)]],
    texture2d<float> gr   [[texture(6)]]
) {
    float3 w = i.w;
    float3 N = normalize(i.n);
    float3 V = normalize(u.eye.xyz - w);
    int k = int(i.mid + 0.5);
    BrgMat m = get_brg_mat(k);
    float shade = u.out.z;  // 0 = Shaded clay, 1 = Textured PBR

    // Baked per-corner Cycles GI irradiance!
    float3 E_bake = (m.pat < 7) ? i.irr : float3(0.28);
    float sh = botsh(bsh, w, N, u, i.pos.xy);
    float ca = caps(w, N, u);
    float lm_lum = dot(E_bake, LUM);

    // Pure clay fast path when shade < 0.01
    if (shade < 0.005) {
        float3 cc = (m.pat == 8) ? float3(.16,.20,.24) : (m.pat == 7) ? float3(.70,.72,.75) : float3(.36,.38,.41);
        Fo o; o.c = float4(clay_shade(w, N, V, cc, lm_lum, sh) * ca, 0.45); o.v = vel(i.c, i.q); return o;
    }

    // Emissive lights
    if (m.pat == 7) {
        float3 clay = clay_shade(w, N, V, float3(.70,.72,.75), 0.6, 1.0);
        Fo o; o.c = float4(mix(clay, m.em, shade), 0.0); o.v = vel(i.c, i.q); return o;
    }

    // Glowing screens & panoramic forward planet viewport
    if (m.pat == 8) {
        float3 srgb = scr.sample(AS, i.uv).rgb;
        float3 lin = pow(max(srgb, 0.0), 2.2);
        // Slightly stronger luminous presence on the main planet viewport & telemetry screens
        bool is_view = (i.uv.x < 0.505 && i.uv.y < 0.38);
        float gain = is_view ? 1.85 : 1.55;
        float nv = saturate(dot(N, V));
        float3 rdir = bridge_reflect(w, reflect(-V, N));
        float f_glass = .04 + .96 * pow(1.0 - nv, 5.0);
        float3 refl = env_sample(env, rdir, 0.4) * f_glass * (is_view ? 0.14 : 0.45);
        float3 col = lin * gain + refl;
        float3 clay = clay_shade(w, N, V, float3(.16,.20,.24), 0.5, 1.0);
        Fo o; o.c = float4(mix(clay, col, shade), 0.0); o.v = vel(i.c, i.q); return o;
    }

    // Micro-detail normal & roughness modulation using wear/grunge triplanar maps
    float3 tn = 0;
    float sc = (m.pat == 1) ? 4.8 : (m.pat == 2) ? 2.6 : (m.pat == 3) ? 1.8 : 1.4;
    float4 W = tr4n(we, w, N, sc, tn);
    float4 G = tr4(gr, w, N, 0.75);
    float3 n = N;
    if (m.pat == 4) {
        // Diamond anti-slip tread plate pattern
        float sx = sin(w.x * 240.0), sy = sin(w.y * 240.0);
        float cx = cos(w.x * 240.0), cy = cos(w.y * 240.0);
        float tr = smoothstep(0.2, 0.65, sx * sy);
        n = normalize(N + float3(cx * sy, sx * cy, 0.0) * 0.14);
        m.ro = mix(m.ro, m.ro - 0.12, tr);
    } else if (m.pat == 1) {
        // Fine pebbled oxblood / dark leather grain
        n = normalize(N + tn * 0.28);
        m.ro = clamp(m.ro + (G.x - 0.5) * 0.18 + (W.w - 0.5) * 0.10, 0.18, 0.85);
        m.al *= mix(0.86, 1.12, G.x);
    } else if (m.pat == 2 || m.pat == 3) {
        // Brushed / bead-blasted metal
        n = normalize(N + tn * (m.pat == 2 ? 0.10 : 0.16));
        m.ro = clamp(m.ro + (G.x - 0.5) * 0.14 + (W.w - 0.5) * 0.10, 0.08, 0.85);
        m.al *= mix(0.90, 1.08, G.x);
    } else if (m.pat == 0) {
        // Painted aerospace panels + subtle worn metallic bevels on edge slot!
        n = normalize(N + tn * 0.10);
        m.ro = clamp(m.ro + (G.x - 0.5) * 0.18, 0.22, 0.85);
        m.al *= mix(0.88, 1.08, G.x);
        if (i.edge > 0.5) {
            float ew = smoothstep(0.48, 0.64, G.x * 0.65 + W.z * 0.85);
            m.al = mix(m.al, float3(0.42, 0.43, 0.45), ew * 0.65);
            m.me = max(m.me, ew * 0.85);
            m.ro = mix(m.ro, 0.30, ew * 0.6);
        }
    } else {
        n = normalize(N + tn * 0.12);
        m.ro = clamp(m.ro + (G.x - 0.5) * 0.10, 0.04, 0.92);
    }
    if (dot(n, V) < 0.02) n = normalize(n + V * (0.02 - dot(n, V)));

    float nv = saturate(dot(n, V)) + 1e-3;
    float3 f0 = mix(float3(0.04), m.al, m.me);
    float3 df = m.al * (1.0 - m.me);

    // Diffuse from baked Cycles GI lightmap (with dynamic robot shadow & contact AO!)
    float dyn_sh = mix(0.28, 1.0, sh) * ca;
    float3 E = E_bake * dyn_sh;
    float3 c = df * E;

    // Specular IBL from prefiltered bridge HDR environment map, scaled by local baked irradiance ratio
    // so shadowed under-console surfaces don't reflect bright ceiling fixtures!
    float3 rdir = bridge_reflect(w, reflect(-V, n));
    float2 fg = ab(m.ro, nv);
    float3 env_diff = env_sample(env, N, 6.0);
    float env_lum = max(dot(env_diff, LUM), 0.015);
    float loc_scale = clamp(dot(E_bake, LUM) / env_lum, 0.08, 2.2) * mix(0.38, 1.0, sh) * ca;
    float3 sp = env_sample(env, rdir, m.ro * 5.8) * loc_scale * (f0 * fg.x + fg.y);
    c += sp;

    // Clearcoat on glass, lacquered red trim, and leather sheen
    if (m.cc > 0.01) {
        float nf = saturate(dot(N, V));
        float fc = m.cc * (0.04 + 0.96 * pow(1.0 - nf, 5.0));
        c += env_sample(env, bridge_reflect(w, reflect(-V, N)), 0.5) * loc_scale * fc * 0.65;
    }

    // Subtle analytic overhead ring key highlight for razor-sharp beveled metal edge glints
    float3 kdir = normalize(float3(0.0, -0.2, 4.15) - w);
    float knl = saturate(dot(n, kdir));
    float kdist = length(float3(0.0, -0.2, 4.15) - w);
    float katt = 1.6 / (kdist * kdist + 1.5);
    c += f0 * ggx(n, V, kdir, max(m.ro, 0.14)) * knl * float3(1.0, .94, .86) * katt * sh * smoothstep(0.02, 0.22, lm_lum) * 0.35;

    float ambf = dot(df * E + sp * 0.5, LUM);
    if (shade < 0.995) {
        float3 clay = clay_shade(w, N, V, float3(.36,.38,.41), lm_lum, sh) * ca;
        c = mix(clay, c, shade);
    }
    Fo o;
    o.c = float4(c, ambf / max(1e-4, dot(c, LUM)));
    o.v = vel(i.c, i.q);
    return o;
}

fragment float4 fdec(
    BOut i [[stage_in]],
    constant U& u [[buffer(1)]],
    texture2d<float> dec [[texture(3)]],
    texture2d<float> env [[texture(1)]]
) {
    if (u.out.z < 0.05) discard_fragment();
    float4 t = dec.sample(AS, i.uv);
    if (t.a < 0.06) discard_fragment();
    float3 lin = pow(max(t.rgb, 0.0), 2.2);
    float3 N = normalize(i.n);
    float3 amb = env_sample(env, N, 6.0) * 0.85 + float3(0.06, 0.08, 0.10);
    return float4(lin * amb, t.a * u.out.z);
}

// ---- Wireframe view: grey solids under the edges of the very same meshes, straight to the screen with four samples ----------
struct VB { packed_float3 p, n, c, e; float g; };
struct MB { float4x4 m, o; float4 q; };
struct LV { packed_float3 p; float s; };            // s: distance to the next line of the mesh
struct QV { packed_float3 p; float s; packed_float3 n; };
struct WF { float4 pos [[position]]; float3 w, n; float ao; };
struct WL { float4 pos [[position]]; float a; };

vertex WF vfill(uint i [[vertex_id]], const device VBrg* v [[buffer(0)]], constant U& u [[buffer(1)]]) {
    WF o; o.w = float3(v[i].p); o.pos = u.vp * float4(o.w, 1.0); o.n = float3(v[i].n);
    o.ao = dot(float3(v[i].irr), LUM); return o;
}
vertex WF vfillq(uint i [[vertex_id]], const device QV* v [[buffer(0)]], constant U& u [[buffer(1)]], constant float4x4& m [[buffer(2)]]) {
    WF o; o.w = (m * float4(float3(v[i].p), 1.0)).xyz; o.pos = u.vp * float4(o.w, 1.0); o.n = (m * float4(float3(v[i].n), 0.0)).xyz;
    o.ao = .5; return o;
}
fragment float4 ffill(WF i [[stage_in]], constant U& u [[buffer(1)]]) {
    float3 N = normalize(i.n), V = normalize(u.eye.xyz - i.w);
    float c = abs(dot(N, V));                                                                   // the lamp sits on the camera
    float a = smoothstep(.0, .42, i.ao);
    return float4(float3(1.0, 1.0, .985) * (.135 + .30 * c * (.70 + .30 * a)), 1.0);
}
// A line that lies closer to its neighbours than two pixels becomes thinner, so that fine parts stay readable from afar
WL edge(float3 w, float s, constant U& u) {
    float3 e = u.eye.xyz - w; float d = length(e); WL o;
    o.pos = u.vp * float4(w + e * .00025, 1.0);
    o.a = clamp(s * u.ex.x / d * .52, .10, 1.0); return o;
}
vertex WL vedge(uint i [[vertex_id]], const device LV* v [[buffer(0)]], constant U& u [[buffer(1)]]) { return edge(float3(v[i].p), v[i].s, u); }
vertex WL vedgeq(uint i [[vertex_id]], const device QV* v [[buffer(0)]], constant U& u [[buffer(1)]], constant float4x4& m [[buffer(2)]]) {
    return edge((m * float4(float3(v[i].p), 1.0)).xyz, v[i].s, u);
}
fragment float4 fedge(WL i [[stage_in]]) { return float4(.035, .020, .400, i.a * .92); }

// ---- Robot v2 in the Bridge -----------------------------------------------------------------------
struct Bo { float4 pos [[position]]; float3 w, n, c, e, l, ln; float3 cc, qq; };
struct SV { float4 pos [[position]]; };
vertex Bo vbot(uint i [[vertex_id]], const device VB* v [[buffer(0)]], constant U& u [[buffer(1)]], constant MB& m [[buffer(2)]]) {
    VB a = v[i]; Bo o;
    float4 w = m.m * float4(float3(a.p), 1.0);
    o.w = w.xyz; o.pos = u.vp * w;
    o.n = (m.m * float4(float3(a.n), 0.0)).xyz;
    o.c = a.c; o.e = a.e; o.l = a.p; o.ln = a.n;
    o.cc = (u.cv * w).xyw;
    o.qq = (u.pv * (m.o * float4(float3(a.p), 1.0))).xyw;
    return o;
}
vertex SV vsbot(uint i [[vertex_id]], const device VB* v [[buffer(0)]], constant float4x4& s [[buffer(1)]], constant MB& m [[buffer(2)]]) {
    SV o; o.pos = s * (m.m * float4(float3(v[i].p), 1.0)); o.pos.z = max(o.pos.z, 0.0); return o;
}

fragment Fo fbot(
    Bo i [[stage_in]],
    constant U& u [[buffer(1)]],
    constant MB& m [[buffer(2)]],
    texture2d<float> env [[texture(1)]],
    depth2d<float>   bsh [[texture(4)]],
    texture2d<float> we  [[texture(5)]],
    texture2d<float> gr  [[texture(6)]],
    texture2d<float> dc  [[texture(7)]]
) {
    float3 N = normalize(i.n), V = normalize(u.eye.xyz - i.w);
    float shade = u.out.z;
    if (shade < 0.005) {
        Fo o; o.c = float4(clay_shade(i.w, N, V, float3(.56, .48, .38), 0.65, 1.0), 0.45); o.v = vel(i.cc, i.qq); return o;
    }

    // the same gold and blue as the presenter
    BM k = botm(i.c.x, i.c.y, i.c.z, i.l, normalize(i.ln), i.e, we, gr, dc, 0.0, m.q.x, m.q.y, u.eye.w);
    float3 n = normalize(N + (m.m * float4(k.n, 0.0)).xyz);
    if (dot(n, V) < 0.0) n = normalize(n - 1.02 * dot(n, V) * V);
    float nv = saturate(dot(n, V)) + 1e-3;
    float3 f0 = mix(float3(0.045), k.b, k.metal), df = k.b * (1.0 - k.metal);

    // Rich bridge IBL diffuse + parallax specular reflections (planet, cyan screens, overhead ring, red chair!)
    float3 E = env_sample(env, n, 6.0) * k.ao * 1.15;
    float so = socc(nv, k.ao, k.ro);
    float3 rdir = bridge_reflect(i.w, reflect(-V, n));
    float2 q = ab(k.ro, nv);
    float3 sp = env_sample(env, rdir, k.ro * 5.6) * so * 1.18;
    float3 c = df * E + sp * (f0 * q.x + q.y);

    // Clearcoat on gold armor & visor glass
    float nf = saturate(dot(N, V));
    float3 rf = bridge_reflect(i.w, reflect(-V, N));
    float fc = k.cc * (0.04 + 0.96 * pow(1.0 - nf, 5.0));
    c = c * (1.0 - fc * 0.55) + env_sample(env, rf, 0.35) * fc * so * 1.2;

    // Overhead warm ring key light + forward cool planetary rim light + soft camera readability fill
    float3 l_top = normalize(float3(0.0, -0.2, 4.15) - i.w);
    float nl_t = saturate(dot(n, l_top));
    c += (df + f0 * ggx(n, V, l_top, max(k.ro, 0.16)) * 0.9 * k.mic) * nl_t * float3(1.15, 1.05, 0.92) * mix(0.55, 1.0, k.ao);

    float3 l_vp = normalize(float3(0.3, 6.8, 2.0) - i.w);
    float nl_v = saturate(dot(n, l_vp));
    c += (df + f0 * ggx(n, V, l_vp, max(k.ro, 0.22)) * 0.7) * nl_v * float3(0.32, 0.65, 0.95) * mix(0.5, 1.0, k.ao);

    float3 l_cam = normalize(V + float3(0.25, -0.1, 0.55));
    c += (df * 0.45 + f0 * ggx(n, V, l_cam, max(k.ro, 0.32)) * 0.45) * saturate(dot(n, l_cam)) * float3(0.18, 0.20, 0.24) * k.ao;

    // Glowing cyan visor eyes/mouth + torso core + forearm telemetry
    c += k.em * 1.25;

    if (shade < 0.995) {
        float3 clay = clay_shade(i.w, N, V, float3(.56, .48, .38), 0.65, 1.0);
        c = mix(clay, c, shade);
    }
    Fo o; o.c = float4(c, 0.55); o.v = vel(i.cc, i.qq); return o;
}

// ---- Fullscreen quad, background, SSAO, TAA, Bloom, Filmic Post & IBL Prefilter -------------------
struct Qv { float4 pos [[position]]; float2 uv; };
vertex Qv vq(uint i [[vertex_id]]) {
    Qv o; float2 p = float2((i << 1) & 2, i & 2);
    o.pos = float4(p * 2.0 - 1.0, 1.0, 1.0); o.uv = float2(p.x, 1.0 - p.y); return o;
}

fragment float4 fbg(Qv i [[stage_in]], constant U& u [[buffer(1)]]) {
    // Maya-style dark slate vertical gradient for wireframe mode
    float3 top = float3(0.145, 0.168, 0.195);
    float3 bot = float3(0.068, 0.080, 0.095);
    float3 c = mix(top, bot, pow(i.uv.y, 0.85));
    return float4(c, 1.0);
}

float3 wpos(float2 uv, float z, constant U& u) {
    z = min(z, .99995);
    float4 a = u.ivp * float4(uv * float2(2, -2) + float2(-1, 1), z, 1.0);
    return a.xyz / a.w;
}
float lz(float z) { return .06 / max(1.0 - z, 1e-7); }

fragment float fssao(Qv i [[stage_in]], constant U& u [[buffer(1)]], depth2d<float> dp [[texture(0)]]) {
    i.uv += u.res.zw * 0.25;
    float z = dp.sample(PS, i.uv); if (z >= 1.0) return 1.0;
    float3 p = wpos(i.uv, z, u);
    float2 e = u.res.zw * 1.5;
    float3 r1 = wpos(i.uv + float2(e.x, 0), dp.sample(PS, i.uv + float2(e.x, 0)), u) - p;
    float3 l1 = p - wpos(i.uv - float2(e.x, 0), dp.sample(PS, i.uv - float2(e.x, 0)), u);
    float3 r2 = wpos(i.uv + float2(0, e.y), dp.sample(PS, i.uv + float2(0, e.y)), u) - p;
    float3 l2 = p - wpos(i.uv - float2(0, e.y), dp.sample(PS, i.uv - float2(0, e.y)), u);
    float3 a = dot(r1, r1) < dot(l1, l1) ? r1 : l1, b = dot(r2, r2) < dot(l2, l2) ? r2 : l2;
    float3 n = normalize(cross(b, a));
    float d = distance(p, u.eye.xyz);
    if (dot(n, u.eye.xyz - p) < 0) n = -n;
    float R = clamp(d * 0.08, 0.14, 0.48);
    float rs = min(R / max(d, 0.2) * 0.95, 0.14);
    float an = ign(i.pos.xy, u.ex.z) * 6.2832, o = 0.0;
    for (int k = 0; k < 10; k++) {
        float t = (k + 0.5) / 10.0;
        float2 q = float2(cos(an + k * 2.39996), sin(an + k * 2.39996) * u.res.x * u.res.w) * rs * t;
        float2 v = i.uv + q;
        float3 s = wpos(v, dp.sample(PS, v), u) - p;
        float l = length(s);
        o += saturate(dot(s, n) / max(l, 1e-4) - 0.12 - 0.004 * d / max(l, 0.02)) * saturate(1.25 - l / R);
    }
    return saturate(1.0 - o * 0.16);
}

fragment float4 fcomp(Qv i [[stage_in]], constant U& u [[buffer(1)]], texture2d<float> c0 [[texture(0)]], depth2d<float> dp [[texture(1)]], texture2d<float> ao [[texture(2)]]) {
    float4 c = c0.sample(PS, i.uv);
    float z = dp.sample(PS, i.uv);
    float D = lz(z);
    float a = 0.0, ws = 0.0;
    float2 h = u.res.zw * 2.0, b = (floor(i.uv / h - 0.5) + 0.5) * h;
    for (int k = 0; k < 4; k++) {
        float2 q = b + h * float2(k & 1, k >> 1);
        float d = lz(dp.sample(PS, q + u.res.zw * 0.25));
        float2 f = 1.0 - abs(i.uv - q) / h;
        float w = (f.x * f.y + 0.02) / (2e-3 + abs(d - D) / D);
        a += w * ao.sample(PS, q).r; ws += w;
    }
    a /= ws;
    float3 o = c.rgb * (1.0 - saturate(c.a) * (1.0 - a) * 0.72);
    return float4(o, 1.0);
}

float3 yc(float3 c) { return float3(.25*c.r + .5*c.g + .25*c.b, .5*c.r - .5*c.b, -.25*c.r + .5*c.g - .25*c.b); }
float3 rgb_(float3 c) { float t = c.x - c.z; return float3(t + c.y, c.x + c.z, t - c.y); }
float3 tm(float3 c) { return c / (1.0 + max(c.r, max(c.g, c.b))); }
float3 itm(float3 c) { return c / max(1e-3, 1.0 - max(c.r, max(c.g, c.b))); }

fragment float4 ftaa(Qv i [[stage_in]], constant U& u [[buffer(1)]], texture2d<float> c0 [[texture(0)]], depth2d<float> dp [[texture(1)]], texture2d<float> ve [[texture(2)]], texture2d<float> hi [[texture(3)]]) {
    float ex = u.out.w;
    float2 e = u.res.zw, rs = float2(abs(u.res.x), u.res.y), O = u.out.xy, oe = 1.0 / O;
    float R = O.x * e.x;
    float2 s0 = i.uv * rs, b0 = floor(s0) + 0.5, fr = b0 - s0;
    float3 m1 = 0, m2 = 0, c = 0; float bz = 2.0, fz = 0.0; float2 bo = 0; float ws = 0.0, wm = 0.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        float2 o = float2(x, y), q = (b0 + o) * e;
        float3 a = yc(tm(max(c0.sample(PS, q).rgb, 0.0) * ex));
        m1 += a; m2 += a * a;
        float2 d = (o + fr - u.ex.xy) * R;
        float w = exp(-2.1 * dot(d, d));
        c += a * w; ws += w; wm = max(wm, w);
        float z = dp.sample(PS, q); fz = max(fz, z); if (z < bz) { bz = z; bo = q; }
    }
    c /= max(ws, 1e-5); m1 /= 9.0; m2 = sqrt(max(m2 / 9.0 - m1 * m1, 0.0));
    float zc = min(lz(bz), 999.0), zf = min(lz(fz), 999.0);
    float2 v = ve.sample(PS, bo).xy, p = i.uv - v;
    if (any(p < 0.0) || any(p > 1.0) || u.res.x < 0.0) return float4(rgb_(mix(c, m1, 0.55)), zc);
    float hz = hi.sample(PS, p).a;
    float2 s = p * O, tc = floor(s - 0.5) + 0.5, f = s - tc;
    float2 w0 = f*(-.5 + f*(1 - .5*f)), w1 = 1 + f*f*(-2.5 + 1.5*f), w2 = f*(.5 + f*(2 - 1.5*f)), w3 = f*f*(-.5 + .5*f), w12 = w1 + w2;
    float2 t0 = (tc - 1) * oe, t3 = (tc + 2) * oe, t12 = (tc + w2 / w12) * oe;
    float3 h = 0; float k = 0;
    { float a = w12.x * w0.y; h += hi.sample(LS, float2(t12.x, t0.y)).rgb * a; k += a;
      a = w0.x * w12.y; h += hi.sample(LS, float2(t0.x, t12.y)).rgb * a; k += a;
      a = w12.x * w12.y; h += hi.sample(LS, t12).rgb * a; k += a;
      a = w3.x * w12.y; h += hi.sample(LS, float2(t3.x, t12.y)).rgb * a; k += a;
      a = w12.x * w3.y; h += hi.sample(LS, float2(t12.x, t3.y)).rgb * a; k += a; }
    h = yc(max(h / k, 0.0));
    float sp = length(v * O);
    float3 g = m2 * mix(1.45, 1.10, saturate(sp * 0.2)) + 0.0008;
    float3 d = (h - m1) / g; float mx = max(abs(d.x), max(abs(d.y), abs(d.z)));
    if (mx > 1.0) h = m1 + (h - m1) / mx;
    float b = mix(0.085, 0.18, saturate(sp * 0.06)) * clamp(wm * 1.3, 0.12, 1.0);
    float lost = saturate((smoothstep(1.25, 1.6, hz / zf) + smoothstep(0.80, 0.62, hz / zc)) * saturate(sp * 0.6));
    return float4(rgb_(mix(mix(h, c, b), mix(c, m1, 0.65), lost)), zc);
}

fragment float4 fdown(Qv i [[stage_in]], texture2d<float> t [[texture(0)]], constant float4& k [[buffer(2)]]) {
    float2 e = k.xy; float3 a = t.sample(LS, i.uv).rgb * 0.25; float3 s = 0;
    for (int y = -1; y <= 1; y += 2) for (int x = -1; x <= 1; x += 2) s += t.sample(LS, i.uv + float2(x, y) * e).rgb;
    a += s * 0.125; s = 0;
    for (int y = -1; y <= 1; y += 2) for (int x = -1; x <= 1; x += 2) s += t.sample(LS, i.uv + float2(x, y) * e * 2.0).rgb;
    a += s * 0.0625;
    if (k.z > 0.5) { a = itm(min(a, 0.985)); float l = dot(a, LUM); a *= smoothstep(0.55, 2.4, l); a = min(a, 18.0); }
    return float4(a, 1.0);
}

fragment float4 fup(Qv i [[stage_in]], texture2d<float> t [[texture(0)]], constant float4& k [[buffer(2)]]) {
    float2 e = k.xy; float3 a = t.sample(LS, i.uv).rgb * 4.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) if (x || y) a += t.sample(LS, i.uv + float2(x, y) * e).rgb * ((x && y) ? 1.0 : 2.0);
    return float4(a / 16.0 * k.w, 1.0);
}

float3 film(float3 x) {
    x = max(x, 0.0);
    const float P = 1.0, a = 1.06, m = .24, l = .30, c = 1.12;
    float l0 = (P - m) * l / a, S0 = m + l0, S1 = m + a * l0, C2 = a * P / (P - S1), CP = -C2 / P;
    float3 w0 = 1.0 - smoothstep(0.0, m, x), w2 = step(m + l0, x), w1 = 1.0 - w0 - w2;
    float3 T = m * pow(x / m, float3(c)), S = P - (P - S1) * exp(CP * (x - S0)), L = m + a * (x - m);
    return saturate(T * w0 + L * w1 + S * w2);
}

fragment float4 fpost(Qv i [[stage_in]], constant U& u [[buffer(1)]], texture2d<float> c0 [[texture(0)]], texture2d<float> bl [[texture(1)]]) {
    float2 e = 1.0 / u.out.xy;
    float3 c = c0.sample(LS, i.uv).rgb;
    float3 a = c0.sample(LS, i.uv + float2(e.x, 0)).rgb, b = c0.sample(LS, i.uv - float2(e.x, 0)).rgb;
    float3 d = c0.sample(LS, i.uv + float2(0, e.y)).rgb, f = c0.sample(LS, i.uv - float2(0, e.y)).rgb;
    float3 mn = min(c, min(min(a, b), min(d, f))), mx = max(c, max(max(a, b), max(d, f)));
    float3 am = sqrt(saturate(min(mn, 1.0 - mx) / max(mx, 1e-4)));
    float3 w = am * -0.14;
    c = saturate((c + (a + b + d + f) * w) / (1.0 + 4.0 * w));
    c = itm(min(c, 0.992));
    c += bl.sample(LS, i.uv).rgb * 0.062;
    float2 q = (i.uv - 0.5) * float2(1.0, 0.86);
    c *= 1.0 - dot(q, q) * 0.42;
    c = mix(dot(c, LUM) * float3(1.0), c, 1.08);
    float3 o = film(c * 1.04);
    o = pow(max(o, 0.0), 1.0 / 2.2);
    o += (ign(i.pos.xy, u.ex.z) - 0.5) / 255.0;
    return float4(o, 1.0);
}

// GGX equirectangular IBL prefilter (used once by --env to build brg_env.bin)
fragment float4 fpref(Qv i [[stage_in]], texture2d<float> src [[texture(0)]], constant float4& k [[buffer(2)]]) {
    float az = (i.uv.x - 0.5) * 6.2831853, el = (0.5 - i.uv.y) * 3.1415927;
    float3 d = float3(cos(el) * sin(az), cos(el) * cos(az), sin(el));
    if (k.x <= 0.001) return float4(src.sample(WS, i.uv, level(0)).rgb, 1.0);
    float a = k.x * k.x;
    float3 T = normalize(cross(d, abs(d.z) < 0.9 ? float3(0, 0, 1) : float3(1, 0, 0)));
    float3 B = cross(d, T);
    float3 c = 0; float w = 0;
    int N = k.x > 0.85 ? 1024 : 768;
    for (int j = 0; j < N; j++) {
        float x = (j + 0.5) / float(N), y = fract(j * 0.61803399);
        float co = sqrt((1.0 - x) / (1.0 + (a * a - 1.0) * x)), si = sqrt(max(0.0, 1.0 - co * co));
        float3 h = d * co + (T * cos(y * 6.2831853) + B * sin(y * 6.2831853)) * si;
        float3 l = (k.x > 0.95) ? h : reflect(-d, h);  // last mip = cosine hemisphere diffuse irradiance!
        float nl = dot(d, l); if (nl <= 0.0) continue;
        float2 q = float2(0.5 + atan2(l.x, l.y) / 6.2831853, 0.5 - asin(clamp(l.z, -1.0, 1.0)) / 3.1415927);
        c += min(src.sample(WS, q, level(k.x * 4.5)).rgb, 18.0) * nl;
        w += nl;
    }
    return float4(c / max(w, 1e-4), 1.0);
}

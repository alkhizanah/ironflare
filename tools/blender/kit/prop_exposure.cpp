// Offline visibility and diffuse transfer for finish_props.py. Distances are metres.
#include <embree4/rtcore.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

struct V {
    float x, y, z;
    V operator+(V b) const {return {x+b.x, y+b.y, z+b.z};}
    V operator-(V b) const {return {x-b.x, y-b.y, z-b.z};}
    V operator*(float t) const {return {x*t, y*t, z*t};}
};

static float dot(V a, V b) {return a.x*b.x + a.y*b.y + a.z*b.z;}
static V cross(V a, V b) {return {a.y*b.z-a.z*b.y, a.z*b.x-a.x*b.z, a.x*b.y-a.y*b.x};}
static V unit(V a) {return a*(1.f/std::sqrt(std::max(dot(a,a), 1.e-20f)));}

struct Lighting {
    float contact, canopy, rain_block;
    V bounced;
};

extern "C" int trace_prop(unsigned nv, unsigned nt, const V* p, const V* normals,
                         const V* rgb, const uint32_t* triangles, Lighting* result) {
    constexpr int rays = 48;
    static RTCDevice device = rtcNewDevice("threads=2");
    if (!device) return -1;
    RTCScene scene = rtcNewScene(device);
    RTCGeometry mesh = rtcNewGeometry(device, RTC_GEOMETRY_TYPE_TRIANGLE);
    // Embree can read four floats at the last vertex. Use its padded storage.
    V* vertices = static_cast<V*>(rtcSetNewGeometryBuffer(mesh, RTC_BUFFER_TYPE_VERTEX,
        0, RTC_FORMAT_FLOAT3, sizeof(V), nv));
    std::copy(p, p+nv, vertices);
    rtcSetSharedGeometryBuffer(mesh, RTC_BUFFER_TYPE_INDEX, 0, RTC_FORMAT_UINT3,
                               triangles, 0, 3*sizeof(uint32_t), nt);
    rtcCommitGeometry(mesh);
    rtcAttachGeometry(scene, mesh);
    rtcReleaseGeometry(mesh);
    rtcCommitScene(scene);

    // Start just inside each face so a thin lip covers the recessed panel,
    // without darkening the coincident outer corner on the other side.
    std::vector<V> inward(nv), pigment(nt);
    for (unsigned i=0; i<nt; ++i) {
        const auto* tri = triangles + 3*i;
        for (int k=0; k<3; ++k) {
            auto a = tri[k], b = tri[(k+1)%3], c = tri[(k+2)%3];
            inward[a] = inward[a] + unit(p[b]-p[a]) + unit(p[c]-p[a]);
            pigment[i] = pigment[i] + rgb[a]*(1.f/3);
        }
    }
    V samples[rays];
    for (int i=0; i<rays; ++i) {
        float r=(i+.5f)/rays, angle=i*2.39996323f;
        samples[i]={std::sqrt(r)*std::cos(angle),std::sqrt(r)*std::sin(angle),std::sqrt(1-r)};
    }
    for (unsigned i=0; i<nv; ++i) {
        V n = unit(normals[i]);
        if (dot(n,n)<.5f) continue;
        V t = unit(cross(n, std::abs(n.y)>.95f ? V{1,0,0} : V{0,1,0}));
        V b = cross(n,t);
        V offset = inward[i] - n*dot(inward[i],n);
        auto origin = p[i] + n*.0018f + unit(offset)*.006f;
        Lighting l{};
        for (auto s:samples) {
            V d = t*s.x + b*s.y + n*s.z;
            RTCRayHit h{};
            h.ray.org_x=origin.x; h.ray.org_y=origin.y; h.ray.org_z=origin.z;
            h.ray.dir_x=d.x; h.ray.dir_y=d.y; h.ray.dir_z=d.z;
            h.ray.tnear=.001f; h.ray.tfar=1.25f; h.ray.mask=~0u;
            h.hit.geomID=RTC_INVALID_GEOMETRY_ID;
            rtcIntersect1(scene,&h);
            if (h.hit.geomID==RTC_INVALID_GEOMETRY_ID) continue;
            float r=h.ray.tfar;
            // The existing game AO rejects the first 6 cm. Resolve small
            // joints separately, fading the longer-range contribution.
            float weight=std::max(0.f,1.f-r/1.25f)/rays;
            l.contact += weight/(1+400*r*r);
            l.canopy += weight*std::max(0.f,d.y);
            l.bounced = l.bounced + pigment[h.hit.primID]*weight;
        }
        // Shelter from precipitation above the sample, including roof eaves.
        for (int j=0; j<8; ++j) {
            RTCRay r{};
            r.org_x=origin.x; r.org_y=origin.y; r.org_z=origin.z;
            r.dir_x=samples[j].x*.53f; r.dir_y=1; r.dir_z=samples[j].y*.53f;
            r.tnear=.002f; r.tfar=3; r.mask=~0u;
            rtcOccluded1(scene,&r);
            if (r.tfar<0) l.rain_block+=1.f/8;
        }
        result[i]=l;
    }
    rtcReleaseScene(scene);
    return rtcGetDeviceError(device);
}

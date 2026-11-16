"""Off-screen GL renderer. Its worker owns all GPU resources, never Pygame.

One coalesced request and one result bound memory during rapid orbit/team changes.
The GPU scene is replaced on team change and unchanged views are not rendered.
"""

from __future__ import annotations

import logging
from threading import Condition, Thread

import numpy as np

LOG = logging.getLogger(__name__)

VERTEX = """
#version 330
uniform mat4 mvp;
in vec3 position;
in vec3 normal;
in vec2 uv;
in vec4 wheel;
uniform float wheel_distance;
out vec3 n;
out vec2 texcoord;
void main() {
    vec3 p = position;
    n = normal;
    if (wheel.w > 0.0) {
        float angle = mod(wheel_distance / wheel.w, 6.283185307);
        float c = cos(angle), s = sin(angle);
        mat3 rotation = mat3(1, 0, 0, 0, c, s, 0, -s, c);
        p = wheel.xyz + rotation * (p - wheel.xyz);
        n = rotation * normal;
    }
    gl_Position = mvp * vec4(p, 1.0);
    texcoord = uv;
}
"""
FRAGMENT = """
#version 330
uniform sampler2D albedo;
uniform vec4 colour;
uniform float alpha_cutoff;
in vec3 n;
in vec2 texcoord;
out vec4 frag;
void main() {
    vec4 base = texture(albedo, texcoord) * colour;
    if (base.a < alpha_cutoff) discard;
    vec3 norm = normalize(n);
    float light = 0.48 + 0.44 * max(dot(norm, normalize(vec3(1, 2, 1))), 0.0)
                       + 0.23 * max(dot(norm, normalize(vec3(-1, 1, -2))), 0.0);
    frag = vec4(base.rgb * light, 1.0);
}
"""


class CarRenderer:
    """Used only on the worker thread, including construction and cleanup."""

    def __init__(self):
        import moderngl
        self.ctx = moderngl.create_standalone_context(require=330)
        self.program = self.ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.parts = []
        self.resources = []
        self.path = None
        self.target = None

    def load(self, path):
        import trimesh
        from PIL import Image
        self.path = None
        for resource in reversed(self.resources):
            resource.release()
        self.resources.clear()
        self.parts.clear()
        scene = trimesh.load_scene(path, process=False)
        from .wheel_animation import wheel_rig, wheel_attributes
        rig = wheel_rig(scene)
        bounds = scene.bounds
        centre = bounds.mean(axis=0)
        extent = float(np.max(bounds[1] - bounds[0]))
        if not np.isfinite(extent) or extent <= 0:
            raise ValueError("Car model has invalid bounds")
        for node in scene.graph.nodes_geometry:
            transform, geometry = scene.graph[node]
            mesh = scene.geometry[geometry]
            world_vertices = trimesh.transform_points(mesh.vertices, transform)
            vertices = (world_vertices - centre) / extent
            normals = mesh.vertex_normals @ np.linalg.inv(transform[:3, :3])
            uv = getattr(mesh.visual, "uv", None)
            if uv is None:
                uv = np.zeros((len(vertices), 2))
            material = getattr(mesh.visual, "material", None)
            picture = getattr(material, "baseColorTexture", None)
            if picture is None:
                picture = getattr(material, "image", None)
            picture = picture.convert("RGBA") if picture is not None else Image.new("RGBA", (1, 1), "white")
            picture.thumbnail((2048, 2048))
            texture = self.ctx.texture(picture.size, 4, picture.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes())
            self.resources.append(texture)
            texture.build_mipmaps()
            colour = getattr(material, "baseColorFactor", None)
            colour = tuple(np.asarray(colour, dtype=float) / 255) if colour is not None else (1, 1, 1, 1)
            wheels = wheel_attributes(world_vertices, getattr(material, "name", ""), rig, centre, extent)
            data = np.column_stack((vertices, normals, uv, wheels)).astype("f4")
            vbo = self.ctx.buffer(data.tobytes())
            self.resources.append(vbo)
            ibo = self.ctx.buffer(np.asarray(mesh.faces, dtype="u4").tobytes())
            self.resources.append(ibo)
            vao = self.ctx.vertex_array(self.program, [(vbo, "3f 3f 2f 4f", "position", "normal", "uv", "wheel")], ibo)
            self.resources.append(vao)
            cutoff = float(getattr(material, "alphaCutoff", None) or 0.5) if getattr(material, "alphaMode", None) == "MASK" else 0.0
            # These supplied exports store decal cutouts in texture alpha but
            # omit glTF alphaMode. Carbon alpha is a packed material channel.
            if "decal" in (getattr(material, "name", "") or "").casefold():
                cutoff = 0.45
            self.parts.append((vao, texture, colour, cutoff))
        self.path = path

    def render(self, request):
        path, size, yaw, pitch, zoom = request[:5]
        distance = request[5] if len(request) > 5 else 0.0
        if self.path != path:
            self.load(path)
        if self.target is None or self.target.size != size:
            if self.target is not None:
                self._release_target()
            self.target = self.ctx.simple_framebuffer(size, components=4)
        self.target.use()
        self.target.clear(0.008, 0.023, 0.035, 1)
        # glTF uses Y up. Orbit an orthographic camera around the model centre.
        eye = np.array([np.cos(pitch) * np.sin(yaw), np.sin(pitch), np.cos(pitch) * np.cos(yaw)])
        right = np.cross([0, 1, 0], eye)
        right /= np.linalg.norm(right)
        up = np.cross(eye, right)
        view = np.eye(4)
        view[:3, :3] = np.array([right, up, eye])
        view[2, 3] = -3
        half_height = max(0.27, 0.60 * size[1] / size[0]) / zoom
        half_width = half_height * size[0] / size[1]
        projection = np.diag([1 / half_width, 1 / half_height, -2 / 3, 1])
        projection[2, 3] = -2
        self.program["mvp"].write(np.asarray(projection @ view, dtype="f4").T.tobytes())
        self.program["wheel_distance"].value = distance
        for vao, texture, colour, cutoff in self.parts:
            texture.use()
            self.program["colour"].value = colour
            self.program["alpha_cutoff"].value = cutoff
            self.ctx.polygon_offset = (-4.0, -4.0) if cutoff else (0.0, 0.0)
            vao.render()
        return self.target.read(components=4, alignment=1)

    def _release_target(self):
        for attachment in self.target.color_attachments:
            attachment.release()
        if self.target.depth_attachment is not None:
            self.target.depth_attachment.release()
        self.target.release()
        self.target = None

    def close(self):
        for resource in reversed(self.resources):
            resource.release()
        if self.target is not None:
            self._release_target()
        self.program.release()
        self.ctx.release()


class CarRenderWorker:
    def __init__(self):
        self.condition = Condition()
        self.request = None
        self.result = None
        self.stopped = False
        self.thread = Thread(target=self._run, name="car-renderer", daemon=True)
        self.thread.start()

    def submit(self, request):
        with self.condition:
            self.request = request
            self.condition.notify()
            return self.result

    def _run(self):
        renderer = None
        previous = None
        failed_path = None
        try:
            while True:
                with self.condition:
                    self.condition.wait_for(lambda: self.stopped or self.request != previous)
                    if self.stopped:
                        return
                    request = self.request
                if failed_path == request[0]:
                    with self.condition:
                        self.result = (request, None, "3D view unavailable")
                        previous = request
                    continue
                failed_path = None
                try:
                    if renderer is None:
                        renderer = CarRenderer()
                    pixels = renderer.render(request)
                    result = (request, pixels, None)
                except Exception:
                    failed_path = request[0]
                    LOG.exception("Unable to render car model %s", request[0])
                    result = (request, None, "3D view unavailable")
                with self.condition:
                    self.result = result
                    previous = request
        finally:
            if renderer is not None:
                renderer.close()

    def close(self):
        with self.condition:
            self.stopped = True
            self.condition.notify()
        self.thread.join(timeout=2)


_worker = None


def car_render_worker():
    global _worker
    if _worker is None:
        _worker = CarRenderWorker()
    return _worker


def close_car_renderer():
    global _worker
    if _worker is not None:
        _worker.close()
        _worker = None

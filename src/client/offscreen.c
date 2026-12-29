// Only linked in the Linux capture build. Keep the game on the same OpenGL
// renderer and let GLFW supply an offscreen framebuffer in place of X11.
#define GLFW_INCLUDE_NONE
#include <GLFW/glfw3.h>
#include <limits.h>

int ifOffscreenInit(void)
{
    glfwInitHint(GLFW_PLATFORM, GLFW_PLATFORM_NULL);
    return glfwInit();
}

void ifOffscreenHints(void)
{
    // Raylib resets these immediately after glfwInit.
    glfwDefaultWindowHints();
    glfwWindowHint(GLFW_CONTEXT_CREATION_API, GLFW_EGL_CONTEXT_API);
    glfwWindowHint(GLFW_VISIBLE, GLFW_FALSE);
}

// A pbuffer has no taskbar or window manager. GLFW's null monitor reports a
// 1070px work area and its resize limits can shrink a live capture to 360px.
void ifOffscreenWorkarea(GLFWmonitor *monitor, int *x, int *y, int *w, int *h)
{
    (void)monitor;
    if (x) *x = 0;
    if (y) *y = 0;
    if (w) *w = INT_MAX;
    if (h) *h = INT_MAX;
}

void ifOffscreenLimits(GLFWwindow *window, int min_w, int min_h, int max_w, int max_h)
{
    // The EGL surface retains its original dimensions for its entire life.
    (void)window;
    (void)min_w;
    (void)min_h;
    (void)max_w;
    (void)max_h;
}

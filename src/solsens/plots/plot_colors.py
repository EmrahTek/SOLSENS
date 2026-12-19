from matplotlib import colormaps
from matplotlib.colors import Normalize


# ------------------------------------------
# Sensor colors
# ------------------------------------------

COLORS = {
    0: "tab:blue",
    45: "tab:orange",
    90: "tab:green"
}


# ------------------------------------------
# Irradiance color map
# ------------------------------------------

CMAP = colormaps["viridis"].with_extremes(
    under="#21112d",
    over="#ef5423",
    bad="#d7dce2"
)


# ------------------------------------------
# Fixed irradiance scale
# ------------------------------------------

POWER = Normalize(
    0,
    1200
)

TICKS = [
    20, 200, 400, 600,
    800, 1000, 1200
]


# ------------------------------------------
# Colorbar
# ------------------------------------------

def colorbar(fig, ax, image, unit):

    if unit == "W/m²":

        bar = fig.colorbar(
            image,
            ax=ax,
            label=unit,
            extend="both",
            ticks=TICKS,
            shrink=0.72,
            pad=0.09
        )

        # Lower measurement limit
        bar.ax.axhline(
            20,
            color="white",
            lw=1
        )

    else:

        fig.colorbar(
            image,
            ax=ax,
            label=unit,
            shrink=0.72,
            pad=0.09
        )

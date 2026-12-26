"""
Certificate layout, taken from certificate_coordinates_updated.xlsx.

All numbers are pixels on a 1754 x 1240 image, origin top-left. A template of any
other size is fine: positions and font sizes are scaled to it automatically.

The sheet's font sizes were estimates (64/28/40/32). These sizes make the text land on
the sheet's own X/Y ranges.
"""
BASE_W, BASE_H = 1754, 1240

BLUE = "#1E4A7B"
BLACK = "#000000"

# (start_x, end_x, start_y)  "ref" is the text the sheet was measured from
COP = {"text": "Certificate of Participation", "x": (474, 1278), "y": 396,
       "font": "Bold", "size": 62, "color": BLUE}
LINE_1 = {"text": "This is to certify that", "x": (747, 1007), "y": 545,
          "font": "Regular", "size": 27, "color": BLACK}
LINE_2 = {"ref": "Mohammad Aman", "x": (694, 1058), "y": 582,          # participant name
          "font": "Bold", "size": 40, "color": BLUE, "max_width": 1200}

# Lines 3 to 7. Text that needs more lines continues below with line 7's range.
BODY_LINES = [(532, 1220, 673), (497, 1255, 720), (510, 1245, 767), (558, 1197, 814), (529, 1224, 861)]
BODY_STEP = 47
BODY_SLACK = 6  # px a line may exceed its range, so words break exactly as on the original
BODY_BLUE = ("SemiBold", 30)
BODY_BLACK = ("Regular", 26)


def body_parts(college_name, event_name):
    """
    f"from {college_name} has participated in {event_name} of techFEST'26 - ... Punjab."
    returned as (text, color) pieces.
    """
    parts = []
    if college_name:  # skipped when the person has no real college on record
        parts += [("from", BLACK), (college_name, BLUE)]
    parts += [
        ("has participated in", BLACK),
        (event_name, BLUE),
        ("of", BLACK),
        ("techFEST'26 - Annual Technical Festival of SLIET", BLUE),
        ("organised by", BLACK),
        ("Sant Longowal Institute of Engineering and Technology, Longowal, Punjab.", BLUE),
    ]
    return parts

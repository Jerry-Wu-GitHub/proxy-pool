import re

# 0 ~ 255,，无前导零
INT8_DEC_PATTERN_STR: str = r"(?:25[0-5]|2[0-4]\d|1\d{2}|[1-9]?\d)"
INT8_DEC_PATTERN: re.Pattern = re.compile(INT8_DEC_PATTERN_STR)

# 0 ~ 65535，无前导零
INT16_DEC_PATTERN_STR: str = r"(?:6553[0-5]|655[0-2]\d|65[0-4]\d{2}|6[0-4]\d{3}|[1-5]\d{4}|[1-9]\d{0,3}|0)"
INT16_DEC_PATTERN: re.Pattern = re.compile(INT16_DEC_PATTERN_STR)

# IPv4 addresses are composed of 32-bit binary numbers, typically represented as four decimal digits,
# with each digit ranging from 0 to 255 separated by a dot (.).
IPV4_PATTERN_STR = rf"(?:{INT8_DEC_PATTERN_STR}\.){{3}}{INT8_DEC_PATTERN_STR}"
IPV4_PATTERN: re.Pattern = re.compile(IPV4_PATTERN_STR)

# port is an integer between 0 and 65535
PORT_PATTERN_STR: str = INT16_DEC_PATTERN_STR
PORT_PATTERN: re.Pattern = re.compile(PORT_PATTERN_STR)

# socket is ip:port
# 前后加边界断言，避免从更长的数字串中截取片段（如把 99999 误当成 9999）
SOCKET_PATTERN_STR: str = (
    rf"(?<![\d.])(?P<ip>{IPV4_PATTERN_STR}):(?P<port>{PORT_PATTERN_STR})(?!\d)"
)
SOCKET_PATTERN: re.Pattern = re.compile(SOCKET_PATTERN_STR)


from ghostvault.protocols.base import ProtocolBase, ProtocolRegistry
from ghostvault.protocols.hybrid_av import HybridAVProtocol
from ghostvault.protocols.image_sequence import ImageSequenceProtocol
from ghostvault.protocols.lsb_audio import LSBAudioProtocol
from ghostvault.protocols.lsb_video import LSBVideoProtocol
from ghostvault.protocols.sstv_like import SSTVLikeProtocol
from ghostvault.protocols.visual_grid import VisualGridProtocol


def build_registry() -> ProtocolRegistry:
    registry = ProtocolRegistry()
    registry.register(LSBVideoProtocol())
    registry.register(LSBAudioProtocol())
    registry.register(HybridAVProtocol())
    registry.register(ImageSequenceProtocol())
    registry.register(VisualGridProtocol())
    registry.register(SSTVLikeProtocol())
    return registry


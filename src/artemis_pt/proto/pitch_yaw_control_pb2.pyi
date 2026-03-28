from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class ControlMode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CONTROL_MODE_UNSPECIFIED: _ClassVar[ControlMode]
    CONTROL_MODE_POSITION: _ClassVar[ControlMode]
    CONTROL_MODE_VELOCITY: _ClassVar[ControlMode]
    CONTROL_MODE_CURRENT: _ClassVar[ControlMode]
    CONTROL_MODE_CURRENT_BASED_POSITION: _ClassVar[ControlMode]
CONTROL_MODE_UNSPECIFIED: ControlMode
CONTROL_MODE_POSITION: ControlMode
CONTROL_MODE_VELOCITY: ControlMode
CONTROL_MODE_CURRENT: ControlMode
CONTROL_MODE_CURRENT_BASED_POSITION: ControlMode

class PositionCommand(_message.Message):
    __slots__ = ("pitch_rad", "yaw_rad")
    PITCH_RAD_FIELD_NUMBER: _ClassVar[int]
    YAW_RAD_FIELD_NUMBER: _ClassVar[int]
    pitch_rad: float
    yaw_rad: float
    def __init__(self, pitch_rad: _Optional[float] = ..., yaw_rad: _Optional[float] = ...) -> None: ...

class VelocityCommand(_message.Message):
    __slots__ = ("pitch_rad_per_sec", "yaw_rad_per_sec")
    PITCH_RAD_PER_SEC_FIELD_NUMBER: _ClassVar[int]
    YAW_RAD_PER_SEC_FIELD_NUMBER: _ClassVar[int]
    pitch_rad_per_sec: float
    yaw_rad_per_sec: float
    def __init__(self, pitch_rad_per_sec: _Optional[float] = ..., yaw_rad_per_sec: _Optional[float] = ...) -> None: ...

class CurrentCommand(_message.Message):
    __slots__ = ("pitch_current", "yaw_current")
    PITCH_CURRENT_FIELD_NUMBER: _ClassVar[int]
    YAW_CURRENT_FIELD_NUMBER: _ClassVar[int]
    pitch_current: float
    yaw_current: float
    def __init__(self, pitch_current: _Optional[float] = ..., yaw_current: _Optional[float] = ...) -> None: ...

class CurrentBasedPositionCommand(_message.Message):
    __slots__ = ("pitch_rad", "yaw_rad", "pitch_current_limit", "yaw_current_limit")
    PITCH_RAD_FIELD_NUMBER: _ClassVar[int]
    YAW_RAD_FIELD_NUMBER: _ClassVar[int]
    PITCH_CURRENT_LIMIT_FIELD_NUMBER: _ClassVar[int]
    YAW_CURRENT_LIMIT_FIELD_NUMBER: _ClassVar[int]
    pitch_rad: float
    yaw_rad: float
    pitch_current_limit: float
    yaw_current_limit: float
    def __init__(self, pitch_rad: _Optional[float] = ..., yaw_rad: _Optional[float] = ..., pitch_current_limit: _Optional[float] = ..., yaw_current_limit: _Optional[float] = ...) -> None: ...

class PitchYawCommand(_message.Message):
    __slots__ = ("timestamp_ns", "mode", "position", "velocity", "current", "current_based_position")
    TIMESTAMP_NS_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    VELOCITY_FIELD_NUMBER: _ClassVar[int]
    CURRENT_FIELD_NUMBER: _ClassVar[int]
    CURRENT_BASED_POSITION_FIELD_NUMBER: _ClassVar[int]
    timestamp_ns: int
    mode: ControlMode
    position: PositionCommand
    velocity: VelocityCommand
    current: CurrentCommand
    current_based_position: CurrentBasedPositionCommand
    def __init__(self, timestamp_ns: _Optional[int] = ..., mode: _Optional[_Union[ControlMode, str]] = ..., position: _Optional[_Union[PositionCommand, _Mapping]] = ..., velocity: _Optional[_Union[VelocityCommand, _Mapping]] = ..., current: _Optional[_Union[CurrentCommand, _Mapping]] = ..., current_based_position: _Optional[_Union[CurrentBasedPositionCommand, _Mapping]] = ...) -> None: ...

class MotorState(_message.Message):
    __slots__ = ("position_rad", "velocity_rad_per_sec", "current", "voltage", "temperature")
    POSITION_RAD_FIELD_NUMBER: _ClassVar[int]
    VELOCITY_RAD_PER_SEC_FIELD_NUMBER: _ClassVar[int]
    CURRENT_FIELD_NUMBER: _ClassVar[int]
    VOLTAGE_FIELD_NUMBER: _ClassVar[int]
    TEMPERATURE_FIELD_NUMBER: _ClassVar[int]
    position_rad: float
    velocity_rad_per_sec: float
    current: float
    voltage: float
    temperature: float
    def __init__(self, position_rad: _Optional[float] = ..., velocity_rad_per_sec: _Optional[float] = ..., current: _Optional[float] = ..., voltage: _Optional[float] = ..., temperature: _Optional[float] = ...) -> None: ...

class PitchYawState(_message.Message):
    __slots__ = ("timestamp_ns", "active_mode", "pitch", "yaw")
    TIMESTAMP_NS_FIELD_NUMBER: _ClassVar[int]
    ACTIVE_MODE_FIELD_NUMBER: _ClassVar[int]
    PITCH_FIELD_NUMBER: _ClassVar[int]
    YAW_FIELD_NUMBER: _ClassVar[int]
    timestamp_ns: int
    active_mode: ControlMode
    pitch: MotorState
    yaw: MotorState
    def __init__(self, timestamp_ns: _Optional[int] = ..., active_mode: _Optional[_Union[ControlMode, str]] = ..., pitch: _Optional[_Union[MotorState, _Mapping]] = ..., yaw: _Optional[_Union[MotorState, _Mapping]] = ...) -> None: ...

class PitchYawFeedback(_message.Message):
    __slots__ = ("state", "pitch_out_of_range", "is_faulted", "last_error")
    STATE_FIELD_NUMBER: _ClassVar[int]
    PITCH_OUT_OF_RANGE_FIELD_NUMBER: _ClassVar[int]
    IS_FAULTED_FIELD_NUMBER: _ClassVar[int]
    LAST_ERROR_FIELD_NUMBER: _ClassVar[int]
    state: PitchYawState
    pitch_out_of_range: bool
    is_faulted: bool
    last_error: str
    def __init__(self, state: _Optional[_Union[PitchYawState, _Mapping]] = ..., pitch_out_of_range: bool = ..., is_faulted: bool = ..., last_error: _Optional[str] = ...) -> None: ...



class ISA:
    RHO_0: float = 1.22500373086629
    T_0: float = 288.15
    P_0: float = 101325.0
    L: float = -0.0065  # Temperature lapse rate (K/m)
    G: float = 9.8065
    R: float = 287.052  # Specific gas constant (J/(kg*K))

    @classmethod
    def density(cls, altitude: float) -> float:
        temp_at_alt = cls.T_0 + (cls.L * altitude)

        exponent = -cls.G / (cls.R * cls.L)
        pressure_at_alt = cls.P_0 * ((temp_at_alt / cls.T_0) ** exponent)
        density_at_alt = pressure_at_alt / (cls.R * temp_at_alt)

        return density_at_alt

    @classmethod
    def pressure(cls, altitude: float) -> float:
        temp_at_alt = cls.T_0 + (cls.L * altitude)

        exponent = -cls.G / (cls.R * cls.L)
        pressure_at_alt = cls.P_0 * ((temp_at_alt / cls.T_0) ** exponent)

        return pressure_at_alt
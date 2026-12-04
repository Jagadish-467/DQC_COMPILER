OPENQASM 2.0;
include "qelib1.inc";

qreg q[16];
creg phase_syndrome[3];
creg bit_syndrome[3];
creg output_measurement[10];

h q[0]; h q[1]; h q[2]; h q[3]; h q[4];
h q[5]; h q[6]; h q[7]; h q[8]; h q[9];
barrier q;

cx q[0], q[1]; rz(0.554) q[1]; cx q[0], q[1];
cx q[1], q[2]; rz(0.554) q[2]; cx q[1], q[2];
cx q[2], q[3]; rz(0.554) q[3]; cx q[2], q[3];
cx q[4], q[5]; rz(0.554) q[5]; cx q[4], q[5];
cx q[6], q[7]; rz(0.554) q[7]; cx q[6], q[7];
cx q[8], q[9]; rz(0.554) q[9]; cx q[8], q[9];
cx q[3], q[4]; rz(0.554) q[4]; cx q[3], q[4];
cx q[7], q[8]; rz(0.554) q[8]; cx q[7], q[8];
barrier q;

cx q[3], q[13]; cx q[4], q[13]; cx q[4], q[14]; cx q[5], q[14];
measure q[13] -> bit_syndrome[0];
measure q[14] -> bit_syndrome[1];

h q[3]; h q[4]; h q[5];
cx q[3], q[10]; cx q[4], q[10]; cx q[4], q[11]; cx q[5], q[11];
h q[3]; h q[4]; h q[5];
measure q[10] -> phase_syndrome[0];
measure q[11] -> phase_syndrome[1];

if (bit_syndrome==1) x q[3];
if (bit_syndrome==2) x q[4];
if (phase_syndrome==1) z q[3];
if (phase_syndrome==2) z q[4];
barrier q;

rx(0.291) q[0]; rx(0.291) q[1]; rx(0.291) q[2]; rx(0.291) q[3];
rx(0.291) q[4]; rx(0.291) q[5]; rx(0.291) q[6]; rx(0.291) q[7];
rx(0.291) q[8]; rx(0.291) q[9];
barrier q;

cx q[0], q[1]; rz(0.832) q[1]; cx q[0], q[1];
cx q[1], q[2]; rz(0.832) q[2]; cx q[1], q[2];
cx q[2], q[3]; rz(0.832) q[3]; cx q[2], q[3];
cx q[3], q[4]; rz(0.832) q[4]; cx q[3], q[4];
cx q[4], q[5]; rz(0.832) q[5]; cx q[4], q[5];
cx q[6], q[7]; rz(0.832) q[7]; cx q[6], q[7];
cx q[7], q[8]; rz(0.832) q[8]; cx q[7], q[8];
cx q[8], q[9]; rz(0.832) q[9]; cx q[8], q[9];
barrier q;

rx(0.145) q[0]; rx(0.145) q[1]; rx(0.145) q[2];
rx(0.145) q[3]; rx(0.145) q[4]; rx(0.145) q[5];
rx(0.145) q[6]; rx(0.145) q[7]; rx(0.145) q[8];
rx(0.145) q[9];
barrier q;

measure q[0] -> output_measurement[0];
measure q[1] -> output_measurement[1];
measure q[2] -> output_measurement[2];
measure q[3] -> output_measurement[3];
measure q[4] -> output_measurement[4];
measure q[5] -> output_measurement[5];
measure q[6] -> output_measurement[6];
measure q[7] -> output_measurement[7];
measure q[8] -> output_measurement[8];
measure q[9] -> output_measurement[9];

# Evaluation

Run evaluated: `output.csv`, traces `20261212T194117`

## Contract checks

- Header matches the output contract: yes
- Rows: 500; scored requests: 500; missing case_ids: none; unexpected case_ids: none

## Summary

- PASS: 463  WARN: 37  FAIL: 0

Most common issues:

- 21 x question asks about a test but comparisons_json is empty
- 14 x numbers in the text not traceable to computed fields
- 4 x question mentions a pending result but the rationale does not address 
- 1 x proposed test decision rule does not name the primary metric

## Verdicts

| case_id | verdict | evidence | reasoning | decision | steps |
|---|---|---|---|---|---|
| case_36 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 449.352548, exact 449.352548, used greedy; asks read: 3 |
| case_37 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 11.312651, exact 11.312651, used greedy; asks read: 0 |
| case_38 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_41 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 35.507628, exact 35.507628, used greedy; asks read: 0 |
| case_43 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 38.563509, exact 38.563509, used greedy; asks read: 2 |
| case_44 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 584.58586, exact 584.58586, used greedy; asks read: 3 |
| case_46 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 32.645494, exact 32.645494, used greedy; asks read: 0 |
| case_47 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 30.985169, exact 30.985169, used greedy; asks read: 0 |
| case_48 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 37.971726, exact 37.971726, used greedy; asks read: 0 |
| case_49 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 25.07313, exact 25.07313, used greedy; asks read: 0 |
| case_50 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 22.054945, exact 22.054945, used greedy; asks read: 0 |
| case_52 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 20.441189, exact 20.441189, used greedy; asks read: 0 |
| case_54 | PASS | ok | ok | ok | checked 12 citations; allocator certificate: greedy 14.237344, exact 14.237344, used greedy; asks read: 0 |
| case_55 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 10 citations; allocator certificate: greedy 11.358258, exact 11.358258, used greedy; asks read: 0 |
| case_57 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 28.439339, exact 28.439339, used greedy; asks read: 0 |
| case_58 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 10.716025, exact 10.716025, used greedy; asks read: 0 |
| case_59 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 28.998243, exact 28.998243, used greedy; asks read: 4 |
| case_60 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 16.065117, exact 16.065117, used greedy; asks read: 1 |
| case_61 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 17.192518, exact 17.192518, used greedy; asks read: 0 |
| case_62 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 11.082561, exact 11.082561, used greedy; asks read: 0 |
| case_63 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_64 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 14.687882, exact 14.687882, used greedy; asks read: 0 |
| case_65 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 30.975658, exact 30.975658, used greedy; asks read: 2 |
| case_67 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 606.022044, exact 606.022044, used greedy; asks read: 2 |
| case_68 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 27.516877, exact 27.516877, used greedy; asks read: 0 |
| case_70 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_71 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 15.093844, exact 15.093844, used greedy; asks read: 0 |
| case_72 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 22.94664, exact 22.94664, used greedy; asks read: 0 |
| case_73 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 25.466438, exact 25.466438, used greedy; asks read: 0 |
| case_74 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_75 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 10.333863, exact 10.333863, used greedy; asks read: 0 |
| case_76 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 21.003501, exact 21.003501, used greedy; asks read: 2 |
| case_77 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 26.995501, exact 26.995501, used greedy; asks read: 0 |
| case_78 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 22.436021, exact 22.436021, used greedy; asks read: 0 |
| case_80 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 31.792376, exact 31.792376, used greedy; asks read: 0 |
| case_81 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 1266.988766, exact 1266.988766, used greedy; asks read: 2 |
| case_82 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 18.799853, exact 18.799853, used greedy; asks read: 4 |
| case_83 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 9 citations; allocator certificate: greedy 6.646265, exact 6.646265, used greedy; asks read: 0 |
| case_85 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 22.900763, exact 22.900763, used greedy; asks read: 0 |
| case_86 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 20.418478, exact 20.418478, used greedy; asks read: 0 |
| case_87 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 10.851419, exact 10.851419, used greedy; asks read: 2 |
| case_88 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 15 citations; allocator certificate: greedy 29.901099, exact 29.901099, used greedy; asks read: 0 |
| case_89 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 18.363064, exact 18.363064, used greedy; asks read: 0 |
| case_90 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 25.182907, exact 25.182907, used greedy; asks read: 0 |
| case_91 | PASS | ok | ok | ok | checked 15 citations; allocator certificate: greedy 31.541284, exact 31.541284, used greedy; asks read: 5 |
| case_93 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 22.032067, exact 22.032067, used greedy; asks read: 0 |
| case_94 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 21.30898, exact 21.30898, used greedy; asks read: 0 |
| case_99 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 25.975318, exact 25.975318, used greedy; asks read: 0 |
| case_100 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 29.038401, exact 29.038401, used greedy; asks read: 4 |
| case_101 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 30.648505, exact 30.648505, used greedy; asks read: 0 |
| case_102 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 38.653872, exact 38.653872, used greedy; asks read: 2 |
| case_103 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 9.885932, exact 9.885932, used greedy; asks read: 0 |
| case_106 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 29.133756, exact 29.133756, used greedy; asks read: 0 |
| case_107 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 46.147507, exact 46.147507, used greedy; asks read: 0 |
| case_109 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_111 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 23.633678, exact 23.633678, used greedy; asks read: 1 |
| case_112 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 31.142831, exact 31.142831, used greedy; asks read: 0 |
| case_113 | PASS | ok | ok | ok | checked 15 citations; allocator certificate: greedy 22.477064, exact 22.477064, used greedy; asks read: 5 |
| case_114 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 29.453015, exact 29.453015, used greedy; asks read: 2 |
| case_115 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_116 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 15.33272, exact 15.33272, used greedy; asks read: 1 |
| case_117 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 32.903226, exact 32.903226, used greedy; asks read: 0 |
| case_118 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_119 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_121 | PASS | ok | ok | ok | checked 15 citations; allocator certificate: greedy 29.152174, exact 29.152174, used greedy; asks read: 5 |
| case_122 | PASS | ok | ok | ok | checked 15 citations; allocator certificate: greedy 23.518868, exact 23.518868, used greedy; asks read: 3 |
| case_123 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 36.085536, exact 36.085536, used greedy; asks read: 0 |
| case_124 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 7.914697, exact 7.914697, used greedy; asks read: 0 |
| case_126 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 9.583489, exact 9.583489, used greedy; asks read: 0 |
| case_127 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 6.285848, exact 6.285848, used greedy; asks read: 0 |
| case_128 | WARN | ok | numbers in the text not traceable to computed fields: ['12'] | ok | checked 10 citations; allocator certificate: greedy 13.959282, exact 13.959282, used greedy; asks read: 0 |
| case_129 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 7.11185, exact 7.11185, used greedy; asks read: 2 |
| case_131 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 30.667321, exact 30.667321, used greedy; asks read: 0 |
| case_132 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 26.871523, exact 26.871523, used greedy; asks read: 0 |
| case_133 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 28.236316, exact 28.236316, used greedy; asks read: 0 |
| case_134 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 40.007112, exact 40.007112, used greedy; asks read: 0 |
| case_135 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 23.606254, exact 23.606254, used greedy; asks read: 2 |
| case_138 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 15 citations; allocator certificate: greedy 24.803571, exact 24.803571, used greedy; asks read: 0 |
| case_139 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 12.084592, exact 12.084592, used greedy; asks read: 2 |
| case_140 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 32.092175, exact 32.092175, used greedy; asks read: 0 |
| case_141 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 24.034717, exact 24.034717, used greedy; asks read: 1 |
| case_142 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 33.774707, exact 33.774707, used greedy; asks read: 0 |
| case_143 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 20.185705, exact 20.185705, used greedy; asks read: 4 |
| case_145 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 24.394444, exact 24.394444, used greedy; asks read: 4 |
| case_147 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 23.679417, exact 23.679417, used greedy; asks read: 1 |
| case_148 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 7.245648, exact 7.245648, used greedy; asks read: 0 |
| case_149 | WARN | ok | numbers in the text not traceable to computed fields: ['28'] | ok | checked 9 citations; allocator certificate: greedy 20.631617, exact 20.631617, used greedy; asks read: 2 |
| case_150 | PASS | ok | ok | ok | checked 15 citations; allocator certificate: greedy 569.219512, exact 569.219512, used greedy; asks read: 3 |
| case_151 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 771.151061, exact 771.151061, used greedy; asks read: 1 |
| case_152 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 45.655151, exact 45.655151, used greedy; asks read: 0 |
| case_153 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 33.921569, exact 33.921569, used greedy; asks read: 6 |
| case_155 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 1060.572776, exact 1060.572776, used greedy; asks read: 2 |
| case_156 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 13.288165, exact 13.288165, used greedy; asks read: 0 |
| case_157 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 28.878756, exact 28.878756, used greedy; asks read: 0 |
| case_158 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 597.510206, exact 597.510206, used greedy; asks read: 2 |
| case_160 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 16.646116, exact 16.646116, used greedy; asks read: 0 |
| case_161 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 12.718165, exact 12.718165, used greedy; asks read: 0 |
| case_162 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 24.493021, exact 24.493021, used greedy; asks read: 0 |
| case_164 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 24.680318, exact 24.680318, used greedy; asks read: 2 |
| case_165 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 23.03794, exact 23.03794, used greedy; asks read: 4 |
| case_166 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 31.062554, exact 31.062554, used greedy; asks read: 0 |
| case_168 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_169 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 32.612916, exact 32.612916, used greedy; asks read: 0 |
| case_170 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 29.449573, exact 29.449573, used greedy; asks read: 0 |
| case_171 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 31.545943, exact 31.545943, used greedy; asks read: 0 |
| case_172 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 6.355996, exact 6.355996, used greedy; asks read: 0 |
| case_173 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 32.756024, exact 32.756024, used greedy; asks read: 0 |
| case_175 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 39.165701, exact 39.165701, used greedy; asks read: 0 |
| case_176 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 25.884383, exact 25.884383, used greedy; asks read: 0 |
| case_177 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 472.426471, exact 472.426471, used greedy; asks read: 2 |
| case_178 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 25.464986, exact 25.464986, used greedy; asks read: 0 |
| case_179 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_180 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 523.08984, exact 523.08984, used greedy; asks read: 1 |
| case_182 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 29.019608, exact 29.019608, used greedy; asks read: 6 |
| case_183 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 582.430494, exact 582.430494, used greedy; asks read: 3 |
| case_184 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 32.927527, exact 32.927527, used greedy; asks read: 0 |
| case_188 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 35.587189, exact 35.587189, used greedy; asks read: 0 |
| case_189 | WARN | ok | numbers in the text not traceable to computed fields: ['11'] | ok | checked 10 citations; allocator certificate: greedy 19.521613, exact 19.521613, used greedy; asks read: 2 |
| case_190 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 31.196789, exact 31.196789, used greedy; asks read: 0 |
| case_191 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_192 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 15.093844, exact 15.093844, used greedy; asks read: 0 |
| case_193 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 34.411054, exact 34.411054, used greedy; asks read: 0 |
| case_195 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 23.79757, exact 23.79757, used greedy; asks read: 4 |
| case_196 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 31.358575, exact 31.358575, used greedy; asks read: 0 |
| case_197 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_198 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 40.138574, exact 40.138574, used greedy; asks read: 0 |
| case_199 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 589.678395, exact 589.678395, used greedy; asks read: 2 |
| case_200 | WARN | ok | numbers in the text not traceable to computed fields: ['7'] | ok | checked 10 citations; allocator certificate: greedy 15.791072, exact 15.791072, used greedy; asks read: 0 |
| case_201 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 16.542794, exact 16.542794, used greedy; asks read: 0 |
| case_202 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 22.243878, exact 22.243878, used greedy; asks read: 2 |
| case_205 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 27.14961, exact 27.14961, used greedy; asks read: 4 |
| case_207 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 16.312347, exact 16.312347, used greedy; asks read: 4 |
| case_208 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 25.964512, exact 25.964512, used greedy; asks read: 0 |
| case_209 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 34.832887, exact 34.832887, used greedy; asks read: 2 |
| case_210 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_211 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 628.320852, exact 628.320852, used greedy; asks read: 3 |
| case_212 | PASS | ok | ok | ok | checked 15 citations; allocator certificate: greedy 435.688177, exact 435.688177, used greedy; asks read: 3 |
| case_213 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 36.81642, exact 36.81642, used greedy; asks read: 0 |
| case_214 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 28.861236, exact 28.861236, used greedy; asks read: 0 |
| case_215 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 38.353309, exact 38.353309, used greedy; asks read: 0 |
| case_216 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 19.189106, exact 19.189106, used greedy; asks read: 0 |
| case_217 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 16.715679, exact 16.715679, used greedy; asks read: 0 |
| case_218 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 31.481481, exact 31.481481, used greedy; asks read: 1 |
| case_219 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 15.360843, exact 15.360843, used greedy; asks read: 0 |
| case_221 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 17.573222, exact 17.573222, used greedy; asks read: 4 |
| case_222 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 242.617355, exact 242.617355, used greedy; asks read: 2 |
| case_224 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 8.857195, exact 8.857195, used greedy; asks read: 4 |
| case_225 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 11.039152, exact 11.039152, used greedy; asks read: 2 |
| case_226 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 10 citations; allocator certificate: greedy 27.162148, exact 27.162148, used greedy; asks read: 3 |
| case_227 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 334.930793, exact 334.930793, used greedy; asks read: 2 |
| case_228 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 9.583489, exact 9.583489, used greedy; asks read: 0 |
| case_229 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 16.820933, exact 16.820933, used greedy; asks read: 0 |
| case_231 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_232 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 6.69275, exact 6.69275, used greedy; asks read: 0 |
| case_233 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 43.774194, exact 43.774194, used greedy; asks read: 5 |
| case_234 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 27.614474, exact 27.614474, used greedy; asks read: 0 |
| case_235 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 8 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_236 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 20.290551, exact 20.290551, used greedy; asks read: 0 |
| case_237 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 26.287322, exact 26.287322, used greedy; asks read: 0 |
| case_238 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 21.64322, exact 21.64322, used greedy; asks read: 2 |
| case_240 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 22.321429, exact 22.321429, used greedy; asks read: 0 |
| case_241 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 23.063424, exact 23.063424, used greedy; asks read: 0 |
| case_242 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 30.459983, exact 30.459983, used greedy; asks read: 0 |
| case_243 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 1133.949387, exact 1133.949387, used greedy; asks read: 1 |
| case_244 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 45.094153, exact 45.094153, used greedy; asks read: 0 |
| case_245 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 24.952741, exact 24.952741, used greedy; asks read: 3 |
| case_246 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 11.095612, exact 11.095612, used greedy; asks read: 0 |
| case_247 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 23.701068, exact 23.701068, used greedy; asks read: 0 |
| case_249 | PASS | ok | ok | ok | checked 17 citations; allocator certificate: greedy 8.324346, exact 8.324346, used greedy; asks read: 0 |
| case_250 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 33.498248, exact 33.498248, used greedy; asks read: 0 |
| case_251 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 43.192488, exact 43.192488, used greedy; asks read: 0 |
| case_253 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 30.540929, exact 30.540929, used greedy; asks read: 2 |
| case_254 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_255 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 48.387097, exact 48.387097, used greedy; asks read: 0 |
| case_256 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 19.330361, exact 19.330361, used greedy; asks read: 0 |
| case_257 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 18.068103, exact 18.068103, used greedy; asks read: 0 |
| case_258 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 13 citations; allocator certificate: greedy 13.975458, exact 13.975458, used greedy; asks read: 0 |
| case_260 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 11.343942, exact 11.343942, used greedy; asks read: 0 |
| case_261 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 25.20576, exact 25.20576, used greedy; asks read: 0 |
| case_263 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 8 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_264 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 21.777936, exact 21.777936, used greedy; asks read: 4 |
| case_265 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 30.223302, exact 30.223302, used greedy; asks read: 0 |
| case_266 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 10.699515, exact 10.699515, used greedy; asks read: 0 |
| case_267 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 30.965078, exact 30.965078, used greedy; asks read: 0 |
| case_268 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 19.835026, exact 19.835026, used greedy; asks read: 0 |
| case_270 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 15.130006, exact 15.130006, used greedy; asks read: 0 |
| case_272 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 14.181983, exact 14.181983, used greedy; asks read: 2 |
| case_273 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 334.472196, exact 334.472196, used greedy; asks read: 2 |
| case_274 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 19.041952, exact 19.041952, used greedy; asks read: 0 |
| case_275 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 11 citations; allocator certificate: greedy 20.583333, exact 20.583333, used greedy; asks read: 0 |
| case_276 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 26.962253, exact 26.962253, used greedy; asks read: 0 |
| case_277 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 28.828829, exact 28.828829, used greedy; asks read: 0 |
| case_281 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_282 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 32.517807, exact 32.517807, used greedy; asks read: 3 |
| case_283 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 23.121387, exact 23.121387, used greedy; asks read: 0 |
| case_285 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 1357.472487, exact 1357.472487, used greedy; asks read: 2 |
| case_287 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 27.180478, exact 27.180478, used greedy; asks read: 0 |
| case_288 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 26.875552, exact 26.875552, used greedy; asks read: 0 |
| case_289 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 40.209087, exact 40.209087, used greedy; asks read: 0 |
| case_290 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 11.100833, exact 11.100833, used greedy; asks read: 0 |
| case_291 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 46.511628, exact 46.511628, used greedy; asks read: 3 |
| case_293 | WARN | ok | numbers in the text not traceable to computed fields: ['41']; question mentions a pending result but the rationale does not address it | ok | checked 17 citations; allocator certificate: greedy 23.52381, exact 23.52381, used greedy; asks read: 3 |
| case_294 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 37.793223, exact 37.793223, used greedy; asks read: 0 |
| case_295 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 32.36554, exact 32.36554, used greedy; asks read: 0 |
| case_296 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 527.518714, exact 527.518714, used greedy; asks read: 3 |
| case_297 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 25.484868, exact 25.484868, used greedy; asks read: 0 |
| case_298 | WARN | ok | numbers in the text not traceable to computed fields: ['15', '5'] | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_299 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 8 citations; allocator certificate: greedy 27.969894, exact 27.969894, used greedy; asks read: 1 |
| case_300 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 32.151059, exact 32.151059, used greedy; asks read: 0 |
| case_302 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 14.061401, exact 14.061401, used greedy; asks read: 0 |
| case_303 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 33.907884, exact 33.907884, used greedy; asks read: 0 |
| case_304 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 1228.634431, exact 1228.634431, used greedy; asks read: 0 |
| case_305 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 8.528785, exact 8.528785, used greedy; asks read: 0 |
| case_306 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 28.819068, exact 28.819068, used greedy; asks read: 0 |
| case_307 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 24.291887, exact 24.291887, used greedy; asks read: 0 |
| case_308 | PASS | ok | ok | ok | checked 12 citations; allocator certificate: greedy 16.101599, exact 16.101599, used greedy; asks read: 0 |
| case_309 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 20.937862, exact 20.937862, used greedy; asks read: 1 |
| case_311 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 5.730659, exact 5.730659, used greedy; asks read: 2 |
| case_312 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_313 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 34.166755, exact 34.166755, used greedy; asks read: 4 |
| case_314 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 28.685699, exact 28.685699, used greedy; asks read: 0 |
| case_315 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 35.244361, exact 35.244361, used greedy; asks read: 2 |
| case_316 | PASS | ok | ok | ok | checked 12 citations; allocator certificate: greedy 54.535337, exact 54.535337, used greedy; asks read: 0 |
| case_317 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 32.929599, exact 32.929599, used greedy; asks read: 0 |
| case_318 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 40.436189, exact 40.436189, used greedy; asks read: 0 |
| case_319 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 11.286886, exact 11.286886, used greedy; asks read: 4 |
| case_320 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 18.248175, exact 18.248175, used greedy; asks read: 4 |
| case_322 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 31.119649, exact 31.119649, used greedy; asks read: 1 |
| case_323 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 18.241974, exact 18.241974, used greedy; asks read: 2 |
| case_325 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 24.711697, exact 24.711697, used greedy; asks read: 0 |
| case_326 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 28.054863, exact 28.054863, used greedy; asks read: 0 |
| case_327 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 9.485589, exact 9.485589, used greedy; asks read: 2 |
| case_328 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 15.263977, exact 15.263977, used greedy; asks read: 4 |
| case_329 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 53.609721, exact 53.609721, used greedy; asks read: 2 |
| case_330 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 12.177855, exact 12.177855, used greedy; asks read: 0 |
| case_331 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 22.655758, exact 22.655758, used greedy; asks read: 0 |
| case_332 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 19.908644, exact 19.908644, used greedy; asks read: 4 |
| case_333 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 9.591972, exact 9.591972, used greedy; asks read: 4 |
| case_334 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 12.805612, exact 12.805612, used greedy; asks read: 0 |
| case_335 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 10.881034, exact 10.881034, used greedy; asks read: 0 |
| case_336 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 32.281553, exact 32.281553, used greedy; asks read: 0 |
| case_337 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 41.566747, exact 41.566747, used greedy; asks read: 0 |
| case_339 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 801.433505, exact 801.433505, used greedy; asks read: 2 |
| case_340 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 24.408612, exact 24.408612, used greedy; asks read: 0 |
| case_342 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 20.387886, exact 20.387886, used greedy; asks read: 0 |
| case_343 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 41.227454, exact 41.227454, used greedy; asks read: 6 |
| case_346 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 28.775898, exact 28.775898, used greedy; asks read: 4 |
| case_347 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 48.852748, exact 48.852748, used greedy; asks read: 0 |
| case_348 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_349 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 19.965773, exact 19.965773, used greedy; asks read: 3 |
| case_350 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 45.473, exact 45.473, used greedy; asks read: 0 |
| case_351 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 39.620611, exact 39.620611, used greedy; asks read: 0 |
| case_352 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 36.225806, exact 36.225806, used greedy; asks read: 5 |
| case_353 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 13 citations; allocator certificate: greedy 13.281544, exact 13.281544, used greedy; asks read: 0 |
| case_354 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 26.369168, exact 26.369168, used greedy; asks read: 0 |
| case_355 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 36.632617, exact 36.632617, used greedy; asks read: 0 |
| case_358 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 23.58871, exact 23.58871, used greedy; asks read: 2 |
| case_359 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 31.766201, exact 31.766201, used greedy; asks read: 0 |
| case_360 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_361 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 31.667184, exact 31.667184, used greedy; asks read: 1 |
| case_362 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 27.189802, exact 27.189802, used greedy; asks read: 0 |
| case_364 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 1353.046818, exact 1353.046818, used greedy; asks read: 2 |
| case_365 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 33.400017, exact 33.400017, used greedy; asks read: 0 |
| case_366 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_367 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 7.961933, exact 7.961933, used greedy; asks read: 0 |
| case_370 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_371 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 30.9546, exact 30.9546, used greedy; asks read: 0 |
| case_372 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 31.997305, exact 31.997305, used greedy; asks read: 0 |
| case_374 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 29.08, exact 29.08, used greedy; asks read: 3 |
| case_375 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 17.36224, exact 17.36224, used greedy; asks read: 4 |
| case_376 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 17.780232, exact 17.780232, used greedy; asks read: 0 |
| case_377 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 29.405112, exact 29.405112, used greedy; asks read: 0 |
| case_378 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 34.325266, exact 34.325266, used greedy; asks read: 0 |
| case_379 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 11.095612, exact 11.095612, used greedy; asks read: 0 |
| case_380 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 14.031441, exact 14.031441, used greedy; asks read: 2 |
| case_382 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 10 citations; allocator certificate: greedy 20.157271, exact 20.157271, used greedy; asks read: 4 |
| case_383 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 51.479601, exact 51.479601, used greedy; asks read: 4 |
| case_384 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 26.490534, exact 26.490534, used greedy; asks read: 0 |
| case_385 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 8.15013, exact 8.15013, used greedy; asks read: 0 |
| case_386 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 4 |
| case_387 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 35.03515, exact 35.03515, used greedy; asks read: 0 |
| case_388 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 21.923621, exact 21.923621, used greedy; asks read: 0 |
| case_389 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 31.155137, exact 31.155137, used greedy; asks read: 1 |
| case_390 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 10.047497, exact 10.047497, used greedy; asks read: 2 |
| case_391 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 26.502831, exact 26.502831, used greedy; asks read: 0 |
| case_392 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 19.578578, exact 19.578578, used greedy; asks read: 2 |
| case_393 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 33.588115, exact 33.588115, used greedy; asks read: 0 |
| case_394 | PASS | ok | ok | ok | checked 17 citations; allocator certificate: greedy 8.324346, exact 8.324346, used greedy; asks read: 0 |
| case_395 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 22.648632, exact 22.648632, used greedy; asks read: 1 |
| case_396 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 21.501572, exact 21.501572, used greedy; asks read: 0 |
| case_397 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 20.418478, exact 20.418478, used greedy; asks read: 0 |
| case_398 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 11.097438, exact 11.097438, used greedy; asks read: 0 |
| case_399 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 978.235137, exact 978.235137, used greedy; asks read: 2 |
| case_400 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 6.836958, exact 6.836958, used greedy; asks read: 0 |
| case_401 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 23.77661, exact 23.77661, used greedy; asks read: 4 |
| case_402 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 15.28032, exact 15.28032, used greedy; asks read: 4 |
| case_404 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 18.55315, exact 18.55315, used greedy; asks read: 4 |
| case_406 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 8.602151, exact 8.602151, used greedy; asks read: 0 |
| case_407 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 239.535536, exact 239.535536, used greedy; asks read: 0 |
| case_408 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_409 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 8.528785, exact 8.528785, used greedy; asks read: 0 |
| case_411 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 31.460674, exact 31.460674, used greedy; asks read: 0 |
| case_412 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 28.35848, exact 28.35848, used greedy; asks read: 0 |
| case_413 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 34.304649, exact 34.304649, used greedy; asks read: 0 |
| case_414 | PASS | ok | ok | ok | checked 15 citations; allocator certificate: greedy 35.086957, exact 35.086957, used greedy; asks read: 5 |
| case_415 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 34.208637, exact 34.208637, used greedy; asks read: 0 |
| case_416 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 4 |
| case_417 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_418 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 39.671492, exact 39.671492, used greedy; asks read: 2 |
| case_419 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 22.150371, exact 22.150371, used greedy; asks read: 0 |
| case_421 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 26.005387, exact 26.005387, used greedy; asks read: 2 |
| case_422 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_423 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 12.962963, exact 12.962963, used greedy; asks read: 0 |
| case_424 | WARN | ok | numbers in the text not traceable to computed fields: ['8.2'] | ok | checked 9 citations; allocator certificate: greedy 23.813024, exact 23.813024, used greedy; asks read: 0 |
| case_425 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 22.956609, exact 22.956609, used greedy; asks read: 0 |
| case_426 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 24.803571, exact 24.803571, used greedy; asks read: 0 |
| case_427 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 45.884512, exact 45.884512, used greedy; asks read: 0 |
| case_429 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 4 |
| case_430 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 17.986218, exact 17.986218, used greedy; asks read: 0 |
| case_431 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 14.837653, exact 14.837653, used greedy; asks read: 2 |
| case_432 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 8 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_433 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 20.777778, exact 20.777778, used greedy; asks read: 0 |
| case_434 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 24.650781, exact 24.650781, used greedy; asks read: 0 |
| case_435 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 26.502831, exact 26.502831, used greedy; asks read: 0 |
| case_436 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_437 | WARN | ok | numbers in the text not traceable to computed fields: ['5'] | ok | checked 10 citations; allocator certificate: greedy 27.447617, exact 27.447617, used greedy; asks read: 0 |
| case_438 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 35.223281, exact 35.223281, used greedy; asks read: 0 |
| case_440 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_441 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 21.392137, exact 21.392137, used greedy; asks read: 0 |
| case_442 | WARN | ok | question mentions a pending result but the rationale does not address it | ok | checked 17 citations; allocator certificate: greedy 23.52381, exact 23.52381, used greedy; asks read: 2 |
| case_443 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 32.7942, exact 32.7942, used greedy; asks read: 0 |
| case_444 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 20.590473, exact 20.590473, used greedy; asks read: 0 |
| case_446 | PASS | ok | ok | ok | checked 15 citations; allocator certificate: greedy 20.150943, exact 20.150943, used greedy; asks read: 3 |
| case_447 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 38.787133, exact 38.787133, used greedy; asks read: 0 |
| case_448 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 22.116904, exact 22.116904, used greedy; asks read: 0 |
| case_449 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 23.47969, exact 23.47969, used greedy; asks read: 0 |
| case_450 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 32.07331, exact 32.07331, used greedy; asks read: 0 |
| case_451 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 272.70831, exact 272.70831, used greedy; asks read: 0 |
| case_452 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 29.476787, exact 29.476787, used greedy; asks read: 0 |
| case_453 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_454 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 22.032067, exact 22.032067, used greedy; asks read: 0 |
| case_455 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 21.923621, exact 21.923621, used greedy; asks read: 0 |
| case_456 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 19.189106, exact 19.189106, used greedy; asks read: 0 |
| case_457 | PASS | ok | ok | ok | checked 15 citations; allocator certificate: greedy 34.494506, exact 34.494506, used greedy; asks read: 0 |
| case_458 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 593.473664, exact 593.473664, used greedy; asks read: 2 |
| case_459 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 20.799568, exact 20.799568, used greedy; asks read: 0 |
| case_460 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 1329.760522, exact 1329.760522, used greedy; asks read: 2 |
| case_461 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_462 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_463 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 24.193715, exact 24.193715, used greedy; asks read: 0 |
| case_464 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 29.608651, exact 29.608651, used greedy; asks read: 0 |
| case_465 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 8.101436, exact 8.101436, used greedy; asks read: 4 |
| case_466 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_467 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 20.576475, exact 20.576475, used greedy; asks read: 0 |
| case_468 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 1893.290014, exact 1893.290014, used greedy; asks read: 1 |
| case_469 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 29.186543, exact 29.186543, used greedy; asks read: 0 |
| case_470 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 19.666758, exact 19.666758, used greedy; asks read: 2 |
| case_471 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 28.117359, exact 28.117359, used greedy; asks read: 0 |
| case_472 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 612.066527, exact 612.066527, used greedy; asks read: 3 |
| case_473 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_474 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 1628.783784, exact 1628.783784, used greedy; asks read: 2 |
| case_477 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_479 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 25.543302, exact 25.543302, used greedy; asks read: 0 |
| case_480 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 26.125484, exact 26.125484, used greedy; asks read: 0 |
| case_481 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_482 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 5.955556, exact 5.955556, used greedy; asks read: 0 |
| case_483 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 26.105221, exact 26.105221, used greedy; asks read: 0 |
| case_484 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 26.880506, exact 26.880506, used greedy; asks read: 0 |
| case_485 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 25.015635, exact 25.015635, used greedy; asks read: 0 |
| case_486 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 43.081833, exact 43.081833, used greedy; asks read: 0 |
| case_487 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_488 | WARN | ok | numbers in the text not traceable to computed fields: ['27'] | ok | checked 10 citations; allocator certificate: greedy 48.041702, exact 48.041702, used greedy; asks read: 0 |
| case_490 | WARN | ok | numbers in the text not traceable to computed fields: ['26', '4']; question mentions a pending result but the rationale does not address it | ok | checked 13 citations; allocator certificate: greedy 30.798077, exact 30.798077, used greedy; asks read: 5 |
| case_491 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 33.664221, exact 33.664221, used greedy; asks read: 0 |
| case_492 | WARN | ok | numbers in the text not traceable to computed fields: ['21'] | ok | checked 10 citations; allocator certificate: greedy 622.37667, exact 622.37667, used greedy; asks read: 1 |
| case_494 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 33.462723, exact 33.462723, used greedy; asks read: 0 |
| case_495 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 16.263736, exact 16.263736, used greedy; asks read: 4 |
| case_497 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_498 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 8.375089, exact 8.375089, used greedy; asks read: 2 |
| case_499 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 36.020583, exact 36.020583, used greedy; asks read: 0 |
| case_500 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 22.298593, exact 22.298593, used greedy; asks read: 4 |
| case_501 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 43.882052, exact 43.882052, used greedy; asks read: 0 |
| case_502 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 22.474541, exact 22.474541, used greedy; asks read: 0 |
| case_503 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 40.039423, exact 40.039423, used greedy; asks read: 0 |
| case_505 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 25.241453, exact 25.241453, used greedy; asks read: 0 |
| case_507 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 28.36094, exact 28.36094, used greedy; asks read: 1 |
| case_510 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 19.845645, exact 19.845645, used greedy; asks read: 1 |
| case_512 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 14.073197, exact 14.073197, used greedy; asks read: 0 |
| case_513 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 25.309749, exact 25.309749, used greedy; asks read: 0 |
| case_514 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 10.088136, exact 10.088136, used greedy; asks read: 0 |
| case_515 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 9.776641, exact 9.776641, used greedy; asks read: 2 |
| case_516 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 29.440288, exact 29.440288, used greedy; asks read: 0 |
| case_517 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 40.994807, exact 40.994807, used greedy; asks read: 0 |
| case_518 | PASS | ok | ok | ok | checked 12 citations; allocator certificate: greedy 39.102422, exact 39.102422, used greedy; asks read: 1 |
| case_519 | PASS | ok | ok | ok | checked 12 citations; allocator certificate: greedy 51.306565, exact 51.306565, used greedy; asks read: 0 |
| case_520 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_521 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 35.216359, exact 35.216359, used greedy; asks read: 3 |
| case_522 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_523 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 44.386202, exact 44.386202, used greedy; asks read: 2 |
| case_525 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 13.294375, exact 13.294375, used greedy; asks read: 0 |
| case_526 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 13.078954, exact 13.078954, used greedy; asks read: 0 |
| case_528 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 39.246694, exact 39.246694, used greedy; asks read: 0 |
| case_529 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 25.154782, exact 25.154782, used greedy; asks read: 0 |
| case_531 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 34.101783, exact 34.101783, used greedy; asks read: 0 |
| case_532 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 350.601636, exact 350.601636, used greedy; asks read: 3 |
| case_533 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 13.246983, exact 13.246983, used greedy; asks read: 4 |
| case_534 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 15.908087, exact 15.908087, used greedy; asks read: 0 |
| case_535 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 29.649052, exact 29.649052, used greedy; asks read: 2 |
| case_536 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 17.780232, exact 17.780232, used greedy; asks read: 0 |
| case_537 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 10.171479, exact 10.171479, used greedy; asks read: 0 |
| case_538 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 42.48464, exact 42.48464, used greedy; asks read: 0 |
| case_539 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 32.694121, exact 32.694121, used greedy; asks read: 0 |
| case_541 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 19.842668, exact 19.842668, used greedy; asks read: 0 |
| case_542 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 1 |
| case_543 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 23.962165, exact 23.962165, used greedy; asks read: 0 |
| case_544 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_545 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 6.024604, exact 6.024604, used greedy; asks read: 2 |
| case_546 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 22.180234, exact 22.180234, used greedy; asks read: 0 |
| case_547 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 1856.169202, exact 1856.169202, used greedy; asks read: 2 |
| case_548 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_550 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 22.263601, exact 22.263601, used greedy; asks read: 0 |
| case_551 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 9 citations; allocator certificate: greedy 20.715539, exact 20.715539, used greedy; asks read: 1 |
| case_552 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 15.61328, exact 15.61328, used greedy; asks read: 0 |
| case_553 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 28.278434, exact 28.278434, used greedy; asks read: 1 |
| case_554 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_555 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 7.573026, exact 7.573026, used greedy; asks read: 2 |
| case_556 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 21.793506, exact 21.793506, used greedy; asks read: 0 |
| case_557 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 223.341299, exact 223.341299, used greedy; asks read: 2 |
| case_559 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 120.131062, exact 120.131062, used greedy; asks read: 2 |
| case_561 | WARN | ok | numbers in the text not traceable to computed fields: ['12'] | ok | checked 10 citations; allocator certificate: greedy 22.154316, exact 22.154316, used greedy; asks read: 0 |
| case_562 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 30.422466, exact 30.422466, used greedy; asks read: 1 |
| case_565 | PASS | ok | ok | ok | checked 12 citations; allocator certificate: greedy 21.432051, exact 21.432051, used greedy; asks read: 0 |
| case_567 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_568 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 27.614138, exact 27.614138, used greedy; asks read: 2 |
| case_569 | PASS | ok | ok | ok | checked 7 citations; allocator certificate: greedy 580.716302, exact 580.716302, used greedy; asks read: 3 |
| case_570 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 18.467927, exact 18.467927, used greedy; asks read: 0 |
| case_571 | WARN | ok | question asks about a test but comparisons_json is empty | ok | checked 9 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_572 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 14.154653, exact 14.154653, used greedy; asks read: 0 |
| case_573 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 34.014075, exact 34.014075, used greedy; asks read: 0 |
| case_574 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 32.98409, exact 32.98409, used greedy; asks read: 0 |
| case_575 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 28.577095, exact 28.577095, used greedy; asks read: 0 |
| case_576 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 9.348503, exact 9.348503, used greedy; asks read: 0 |
| case_577 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 333.299758, exact 333.299758, used greedy; asks read: 1 |
| case_578 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 13.702756, exact 13.702756, used greedy; asks read: 0 |
| case_579 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 23.063424, exact 23.063424, used greedy; asks read: 0 |
| case_580 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 19.221143, exact 19.221143, used greedy; asks read: 1 |
| case_581 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 32.340593, exact 32.340593, used greedy; asks read: 0 |
| case_582 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 26.646139, exact 26.646139, used greedy; asks read: 0 |
| case_584 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 14.905445, exact 14.905445, used greedy; asks read: 0 |
| case_585 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 25.538512, exact 25.538512, used greedy; asks read: 0 |
| case_586 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 0 |
| case_587 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 35.847053, exact 35.847053, used greedy; asks read: 0 |
| case_588 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 22.436021, exact 22.436021, used greedy; asks read: 0 |
| case_589 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 569.646847, exact 569.646847, used greedy; asks read: 2 |
| case_590 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 24.174053, exact 24.174053, used greedy; asks read: 1 |
| case_591 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 415.375566, exact 415.375566, used greedy; asks read: 3 |
| case_592 | WARN | ok | numbers in the text not traceable to computed fields: ['26']; question mentions a pending result but the rationale does not address it | ok | checked 13 citations; allocator certificate: greedy 27.259615, exact 27.259615, used greedy; asks read: 5 |
| case_593 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 34.557757, exact 34.557757, used greedy; asks read: 0 |
| case_595 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 28.873917, exact 28.873917, used greedy; asks read: 0 |
| case_596 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 21.975003, exact 21.975003, used greedy; asks read: 0 |
| case_597 | WARN | ok | proposed test decision rule does not name the primary metric | ok | checked 8 citations; allocator certificate: greedy 8.477666, exact 8.477666, used greedy; asks read: 2 |
| case_598 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 23.48, exact 23.48, used greedy; asks read: 3 |
| case_599 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 24.356507, exact 24.356507, used greedy; asks read: 0 |
| case_600 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 16.521279, exact 16.521279, used greedy; asks read: 4 |
| case_601 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 28.387379, exact 28.387379, used greedy; asks read: 0 |
| case_602 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 34.366051, exact 34.366051, used greedy; asks read: 0 |
| case_603 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 28.646136, exact 28.646136, used greedy; asks read: 0 |
| case_604 | WARN | ok | numbers in the text not traceable to computed fields: ['2.2'] | ok | checked 10 citations; allocator certificate: greedy 27.238061, exact 27.238061, used greedy; asks read: 2 |
| case_605 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 18.254542, exact 18.254542, used greedy; asks read: 0 |
| case_606 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 318.01401, exact 318.01401, used greedy; asks read: 2 |
| case_607 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 28.315674, exact 28.315674, used greedy; asks read: 0 |
| case_608 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 29.338521, exact 29.338521, used greedy; asks read: 0 |
| case_609 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 7.352248, exact 7.352248, used greedy; asks read: 2 |
| case_610 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 1250.613819, exact 1250.613819, used greedy; asks read: 0 |
| case_611 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 33.651905, exact 33.651905, used greedy; asks read: 0 |
| case_612 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 6.285848, exact 6.285848, used greedy; asks read: 0 |
| case_613 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 32.392101, exact 32.392101, used greedy; asks read: 0 |
| case_614 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 25.238887, exact 25.238887, used greedy; asks read: 0 |
| case_617 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 31.530269, exact 31.530269, used greedy; asks read: 0 |
| case_618 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 11.305586, exact 11.305586, used greedy; asks read: 4 |
| case_619 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 8.981196, exact 8.981196, used greedy; asks read: 2 |
| case_620 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 14.242668, exact 14.242668, used greedy; asks read: 0 |
| case_621 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 26.925038, exact 26.925038, used greedy; asks read: 2 |
| case_622 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 24.933784, exact 24.933784, used greedy; asks read: 0 |
| case_624 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 25.492862, exact 25.492862, used greedy; asks read: 0 |
| case_625 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 24.714324, exact 24.714324, used greedy; asks read: 0 |
| case_626 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 34.735414, exact 34.735414, used greedy; asks read: 4 |
| case_627 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 19.835026, exact 19.835026, used greedy; asks read: 0 |
| case_628 | PASS | ok | ok | ok | checked 16 citations; allocator certificate: greedy 31.371676, exact 31.371676, used greedy; asks read: 4 |
| case_629 | PASS | ok | ok | ok | checked 10 citations; allocator certificate: greedy 16.937036, exact 16.937036, used greedy; asks read: 0 |
| case_631 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 9.103641, exact 9.103641, used greedy; asks read: 4 |
| case_632 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 34.943206, exact 34.943206, used greedy; asks read: 0 |
| case_634 | PASS | ok | ok | ok | checked 8 citations; allocator certificate: greedy 0, exact 0, used greedy; asks read: 2 |
| case_635 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 25.528334, exact 25.528334, used greedy; asks read: 2 |
| case_638 | PASS | ok | ok | ok | checked 13 citations; allocator certificate: greedy 35.028542, exact 35.028542, used greedy; asks read: 0 |
| case_639 | PASS | ok | ok | ok | checked 14 citations; allocator certificate: greedy 35.028542, exact 35.028542, used greedy; asks read: 0 |
| case_640 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 33.277211, exact 33.277211, used greedy; asks read: 0 |
| case_641 | PASS | ok | ok | ok | checked 9 citations; allocator certificate: greedy 37.135279, exact 37.135279, used greedy; asks read: 0 |
| case_642 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 17.391304, exact 17.391304, used greedy; asks read: 0 |
| case_643 | PASS | ok | ok | ok | checked 11 citations; allocator certificate: greedy 17.391304, exact 17.391304, used greedy; asks read: 0 |

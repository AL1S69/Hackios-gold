/* MT6359P AUXADC0: ready + 15 bits, 1.8 V reference x 7/2.
 * Gold DT battery0_profile_t1, 25 C; evenly spaced discharge samples in 0.1mV.
 * Display estimate only. Never used to control charging or power-off. */
static int gold_mv(unsigned raw){
    if(!(raw & 0x8000) || raw>=65535)return -1;
    int mv=(int)(((raw&32767)*6300u+16384)/32768);
    return mv>=2800 && mv<=4550?mv:-1;
}
static int gold_estimate(int mv){
    static const unsigned short curve[]={
        44450,44346,44181,44036,43904,43782,43666,43551,43433,43318,
        43203,43082,42957,42833,42708,42580,42450,42319,42192,42065,
        41937,41809,41684,41561,41437,41314,41196,41078,40964,40847,
        40735,40625,40517,40413,40308,40204,40102,40005,39909,39814,
        39718,39619,39517,39403,39270,39124,39004,38903,38819,38745,
        38675,38608,38549,38494,38439,38386,38336,38288,38243,38200,
        38158,38115,38079,38040,38007,37974,37941,37911,37882,37851,
        37817,37772,37720,37673,37624,37576,37529,37485,37445,37409,
        37370,37315,37248,37185,37127,37057,36975,36909,36888,36874,
        36860,36835,36787,36614,36254,35717,35006,34002,32360,28795};
    if(mv<2800 || mv>4550)return -1;
    int v=mv*10;
    if(v>=curve[0])return 100;
    for(int i=1;i<100;i++)if(v>=curve[i]){
        int span=curve[i-1]-curve[i];
        return ((99-i)*100*span+(v-curve[i])*100+49*span)/(99*span);
    }
    return 0;
}

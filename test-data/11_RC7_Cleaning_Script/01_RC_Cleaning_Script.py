def clean_rc7(rc7):
    
    rc7 = (rc7
        .drop_duplicates()
        .apply(pd.to_numeric, errors="coerce")
        .query("STAT == @state_cd and SESON == @season_cd and ST == @st_cd")
        .assign(
            YR = year
            ,CROP = lambda x : x['CROP'].replace({55:12, 57:56, 52:14})       #adjusting cotton & sugarcane crop code
            #,REJ = lambda x : x['REJ'].apply(lambda y : 0 if (y!=1 or x['STAGIN'].isin([1, 2, 3])) else 1)
            ,REJ = lambda x : (
                x['REJ']
                .where(x['STAGIN'].isin([1,2,3]),0)
                .where(x['REJ'].isin([0]), 0)
            )
            ,RSV = lambda x: x['RSV'].where(x["RSV"].isin([0, 1, 2, 3, 9]), 0)
            ,REXML = lambda x: x["REXML"].where(
                        ~(x["STAGIN"].isin([2, 3]) & ~x["REXML"].isin([1, 2, 3, 4, 9])),
                        9
            )
            ,CFC = lambda x: x["CFC"].where(
                        ~(x["STAGIN"].isin([1, 2]) & ~x["CFC"].isin([1, 2, 3, 4])),
                        4
            )
            ,RCSSN = lambda x: x["RCSSN"].where(
                ~(x["STAGIN"].isin([1, 2]) & ~x["RCSSN"].isin([0, 1, 2, 3, 9])),
                0
            )
            ,EQST = lambda x: x["EQST"].where(
                ~(x["STAGIN"].isin([1, 2]) & x["EQST"].isna()),
                9
            )
            ,EQSB = lambda x: x["EQSB"].where(
                ~(x["STAGIN"].isin([1, 2]) & x["EQSB"].isna()),
                9
            )
            ,EQSW = lambda x: x["EQSW"].where(
                ~(x["STAGIN"].isin([1, 2]) & x["EQSW"].isna()),
                9
            )
            ,EQSP = lambda x: x["EQSP"].where(
                ~(x["STAGIN"].isin([1, 2]) & x["EQSP"].isna()),
                9
            )
            ,QTYG = lambda x: (
                x["QTYG"]
                .where(x["STAGIN"] != 2, None)
                .where(~(x["STAGIN"].eq(1) & x["CROPCON"].eq(4)), 0)
            )
            ,QTYP = lambda x: (
                x["QTYP"]
                .where(x["STAGIN"] != 2, None)
                .where(~(x["STAGIN"].eq(1) & x["CROPCON"].eq(4)), 0)
            )
            ,E13 = lambda x : np.where((x['REJ']==1) | np.isin(x["STAGIN"], [2,3]), None, x["E13"])
            ,E14 = lambda x : np.where((x['REJ']==1) | (x['STAGIN']==3), None, np.where(np.isin(x['CROP'], [14,33,44]), 8, x['E14']))
            ,AFFECT = lambda x: x['AFFECT'].where(~((x['STAGIN'].isin([1,2])) & (x['CROPCON'].isin([1,2]))), 0)
            ,NIRR = lambda x : np.where(x['NIRR'].isna(), 0, x['NIRR'])
            ,IRR = lambda x : np.where(x['NIRR']>0, 1, 0)
            ,CODN = lambda x : np.where(x['QTN']>0, 1, x['CODN'])
            ,CODP = lambda x : np.where(x['QTP']>0, 2, x['CODP'])
            ,CODK = lambda x : np.where(x['QTK']>0, 3, x['CODK'])
            ,QTN = lambda x : np.where(x['CODN']==9, 0, np.where(x['CODN']==8, None, x['QTN']))
            ,QTP = lambda x : np.where(x['CODP']==9, 0, np.where(x['CODP']==8, None, x['QTP']))
            ,QTK = lambda x : np.where(x['CODK']==9, 0, np.where(x['CODK']==8, None, x['QTK']))
            ,FERTC = lambda x : np.where(((x['QTN']>0) | (x['QTP']>0) | (x['QTK']>0) | (x['CODN']==9) | (x['CODP']==9) | (x['CODK']==9)), 1, 0)
        )
    )
    
    lost_cols = ['CCE', 'CFC', 'RCSSN', 'E1', 'E2', 'E9', 'E10', 'E11', 'E12', 
                 'ADH', 'QTYG', 'QTYP', 'E13', 'EQST', 'EQSB', 'EQSW', 'EQSP',
                 'E14', 'STYPE', 'E3', 'SVARC', 'SEEDR', 'E4', 'IRR', 'E5',
                 'IRRP', 'NIRR', 'FERTC', 'E6', 'QTN', 'CODN', 'QTP', 'CODP',
                 'QTK', 'CODK', 'MANUR', 'E7', 'PEST', 'E8', 'E15','CROPER', 
                 'CROPCON', 'AFFECT']
    
    for col in lost_cols:
        rc7.loc[rc7['STAGIN']==3, col] = np.nan
    
    return rc7
